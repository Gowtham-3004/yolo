"""
Qwen3 TTS — Text-to-Speech Engine with Streaming Support

Uses Qwen3-TTS-12Hz-1.7B-CustomVoice for speech synthesis.
Supports sentence-level streaming: splits responses into sentences,
synthesizes and plays each one as it arrives for lower perceived latency.
"""

import re
import threading
import queue
import time

import numpy as np
import sounddevice as sd
import torch
from qwen_tts import Qwen3TTSModel

import config


def split_into_sentences(text: str) -> list[str]:
    """
    Split text into sentences for streaming TTS.
    
    Splits on sentence-ending punctuation while keeping the punctuation
    attached to the sentence. Merges very short fragments.
    """
    # Split on sentence boundaries (., !, ?) followed by space or end
    parts = re.split(r'(?<=[.!?])\s+', text.strip())
    
    # Merge very short fragments (< 10 chars) with the next sentence
    sentences = []
    buffer = ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if buffer:
            buffer += " " + part
        else:
            buffer = part
        
        # Only emit if the buffer is long enough or it's the last part
        if len(buffer) >= 10 or part == parts[-1]:
            sentences.append(buffer)
            buffer = ""
    
    if buffer:
        if sentences:
            sentences[-1] += " " + buffer
        else:
            sentences.append(buffer)
    
    return sentences if sentences else [text]


class TextToSpeech:
    """Text-to-speech with sentence-level streaming playback."""

    def __init__(self):
        self._model = None
        self._is_loaded = False
        self._is_speaking = False
        self._stop_requested = False
        self._playback_lock = threading.Lock()
        self._audio_queue = queue.Queue()

    def load(self):
        """Load the Qwen3 TTS model."""
        if self._is_loaded:
            return

        print("🔊  Loading Qwen3 TTS model...")

        # Device selection
        # Note: MPS crashes on Qwen3 TTS due to matmul shape issues, so we skip it.
        if torch.cuda.is_available():
            device = "cuda:0"
            dtype = torch.bfloat16
            attn_impl = "flash_attention_2"
        else:
            device = "cpu"
            dtype = torch.float32
            attn_impl = "sdpa"

        print(f"   Using device: {device} (dtype: {dtype})")

        self._model = Qwen3TTSModel.from_pretrained(
            config.TTS_MODEL,
            device_map=device,
            dtype=dtype,
            attn_implementation=attn_impl,
        )

        self._is_loaded = True
        print("✅  TTS model loaded and ready!")

    def speak(self, text: str, blocking: bool = True):
        """
        Synthesize speech and play it. Uses streaming if enabled.

        Args:
            text: The text to speak.
            blocking: If True, waits until all playback finishes.
        """
        if not self._is_loaded:
            raise RuntimeError("TTS model not loaded. Call load() first.")

        if not text.strip():
            return

        self._stop_requested = False

        if config.TTS_STREAMING:
            if blocking:
                self._stream_speak(text)
            else:
                thread = threading.Thread(target=self._stream_speak, args=(text,), daemon=True)
                thread.start()
        else:
            if blocking:
                self._synthesize_and_play(text)
            else:
                thread = threading.Thread(target=self._synthesize_and_play, args=(text,), daemon=True)
                thread.start()

    def _stream_speak(self, text: str):
        """
        Sentence-level streaming TTS.
        
        Splits text into sentences, then uses a producer-consumer pattern:
        - Producer thread: synthesizes each sentence sequentially
        - Main thread: plays audio chunks as they become available
        
        This means the user hears sentence 1 while sentence 2 is being synthesized.
        """
        with self._playback_lock:
            self._is_speaking = True
            self._stop_requested = False
            
            sentences = split_into_sentences(text)
            
            if len(sentences) <= 1:
                # Single sentence, no need for streaming overhead
                self._synthesize_and_play_internal(text)
                self._is_speaking = False
                return

            audio_queue = queue.Queue()
            synth_done = threading.Event()

            # Producer: synthesize sentences in background
            def synthesize_worker():
                for i, sentence in enumerate(sentences):
                    if self._stop_requested:
                        break
                    try:
                        gen_kwargs = {
                            "text": sentence,
                            "language": config.TTS_LANGUAGE,
                            "speaker": config.TTS_SPEAKER,
                        }
                        if config.TTS_INSTRUCT:
                            gen_kwargs["instruct"] = config.TTS_INSTRUCT

                        wavs, sr = self._model.generate_custom_voice(**gen_kwargs)
                        
                        audio_data = wavs[0]
                        if isinstance(audio_data, torch.Tensor):
                            audio_data = audio_data.cpu().numpy()
                        
                        audio_queue.put((audio_data, sr, i))
                    except Exception as e:
                        print(f"⚠️  TTS synthesis error on sentence {i}: {e}")
                
                synth_done.set()

            synth_thread = threading.Thread(target=synthesize_worker, daemon=True)
            synth_thread.start()

            # Consumer: play audio chunks as they arrive
            try:
                played = 0
                while not self._stop_requested:
                    try:
                        audio_data, sr, idx = audio_queue.get(timeout=0.2)
                    except queue.Empty:
                        if synth_done.is_set() and audio_queue.empty():
                            break
                        continue

                    if self._stop_requested:
                        break

                    # Normalize
                    max_val = np.max(np.abs(audio_data))
                    if max_val > 0:
                        audio_data = audio_data / max_val * 0.9

                    sd.play(audio_data, sr)
                    sd.wait()
                    played += 1

            except Exception as e:
                print(f"⚠️  TTS playback error: {e}")
            finally:
                synth_thread.join(timeout=5)
                self._is_speaking = False

    def _synthesize_and_play(self, text: str):
        """Generate audio from text and play it (non-streaming)."""
        with self._playback_lock:
            self._is_speaking = True
            self._synthesize_and_play_internal(text)
            self._is_speaking = False

    def _synthesize_and_play_internal(self, text: str):
        """Core synthesis + playback logic."""
        try:
            gen_kwargs = {
                "text": text,
                "language": config.TTS_LANGUAGE,
                "speaker": config.TTS_SPEAKER,
            }
            if config.TTS_INSTRUCT:
                gen_kwargs["instruct"] = config.TTS_INSTRUCT

            wavs, sr = self._model.generate_custom_voice(**gen_kwargs)

            if self._stop_requested:
                return

            audio_data = wavs[0]
            if isinstance(audio_data, torch.Tensor):
                audio_data = audio_data.cpu().numpy()

            # Normalize to prevent clipping
            max_val = np.max(np.abs(audio_data))
            if max_val > 0:
                audio_data = audio_data / max_val * 0.9

            sd.play(audio_data, sr)
            sd.wait()

        except Exception as e:
            print(f"⚠️  TTS error: {e}")

    def stop(self):
        """Stop any ongoing synthesis and playback."""
        self._stop_requested = True
        self._is_speaking = False
        try:
            sd.stop()
        except Exception:
            pass

    @property
    def is_speaking(self) -> bool:
        """Whether audio is currently being played."""
        return self._is_speaking
