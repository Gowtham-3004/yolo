"""
Kyutai STT + Silero VAD — Streaming Speech-to-Text with Voice Activity Detection

Uses Silero VAD for robust speech detection and moshi-mlx for transcription.
VAD operates at 16kHz, STT at 24kHz — audio is resampled as needed.
"""

import json
import queue
import threading
import time

import mlx.core as mx
import mlx.nn as nn
import numpy as np
import rustymimi
import sentencepiece
import sounddevice as sd
import torch
from huggingface_hub import hf_hub_download
from moshi_mlx import models, utils

import config


class SileroVAD:
    """Silero Voice Activity Detection — detects speech start/end in real-time."""

    def __init__(self):
        self._model = None
        self._is_loaded = False

    def load(self):
        """Load the Silero VAD model."""
        if self._is_loaded:
            return

        print("🔍  Loading Silero VAD...")
        self._model, _ = torch.hub.load(
            repo_or_dir="snakers4/silero-vad",
            model="silero_vad",
            force_reload=False,
            onnx=False,
        )
        self._model.eval()
        self._is_loaded = True
        print("✅  VAD loaded!")

    def reset(self):
        """Reset VAD internal state for a new utterance."""
        if self._model is not None:
            self._model.reset_states()

    def get_speech_prob(self, audio_chunk: np.ndarray) -> float:
        """
        Get speech probability for an audio chunk.

        Args:
            audio_chunk: Float32 audio at 16kHz, shape (512,)

        Returns:
            Speech probability (0.0 - 1.0)
        """
        tensor = torch.from_numpy(audio_chunk).float()
        with torch.no_grad():
            prob = self._model(tensor, config.VAD_SAMPLE_RATE).item()
        return prob


class StreamingSTT:
    """Real-time streaming speech-to-text with VAD gating."""

    def __init__(self):
        self._model = None
        self._text_tokenizer = None
        self._audio_tokenizer = None
        self._gen = None
        self._lm_config = None
        self._is_loaded = False
        self._audio_queue = queue.Queue()
        self._listening = False
        self.vad = SileroVAD()

    def load(self):
        """Load the STT model, tokenizers, VAD, and warm up."""
        if self._is_loaded:
            return

        # Load VAD first (it's fast)
        self.vad.load()
        print()

        print("🎙️  Loading Kyutai STT model...")
        hf_repo = config.STT_MLX_REPO

        # Load configuration
        lm_config_path = hf_hub_download(hf_repo, "config.json")
        with open(lm_config_path, "r") as f:
            lm_config_dict = json.load(f)

        # Load model weights
        mimi_weights_path = hf_hub_download(hf_repo, lm_config_dict["mimi_name"])
        moshi_name = lm_config_dict.get("moshi_name", "model.safetensors")
        moshi_weights_path = hf_hub_download(hf_repo, moshi_name)
        tokenizer_path = hf_hub_download(hf_repo, lm_config_dict["tokenizer_name"])

        # Build LM config and model
        self._lm_config = models.LmConfig.from_config_dict(lm_config_dict)
        self._model = models.Lm(self._lm_config)
        self._model.set_dtype(mx.bfloat16)

        # Handle quantized weights
        if moshi_weights_path.endswith(".q4.safetensors"):
            nn.quantize(self._model, bits=4, group_size=32)
        elif moshi_weights_path.endswith(".q8.safetensors"):
            nn.quantize(self._model, bits=8, group_size=64)

        print(f"   Loading model weights...")
        if hf_repo.endswith("-candle"):
            self._model.load_pytorch_weights(moshi_weights_path, self._lm_config, strict=True)
        else:
            self._model.load_weights(moshi_weights_path, strict=True)

        # Load tokenizers
        print(f"   Loading text tokenizer...")
        self._text_tokenizer = sentencepiece.SentencePieceProcessor(tokenizer_path)

        print(f"   Loading audio tokenizer (Mimi)...")
        generated_codebooks = self._lm_config.generated_codebooks
        other_codebooks = self._lm_config.other_codebooks
        mimi_codebooks = max(generated_codebooks, other_codebooks)
        self._audio_tokenizer = rustymimi.Tokenizer(mimi_weights_path, num_codebooks=mimi_codebooks)

        # Warm up
        print("   Warming up model...")
        self._model.warmup()
        self._is_loaded = True
        print("✅  STT model loaded and ready!")

    def _reset_generator(self):
        """Create a fresh generator for a new transcription session."""
        self._gen = models.LmGen(
            model=self._model,
            max_steps=config.STT_MAX_STEPS,
            text_sampler=utils.Sampler(top_k=config.STT_TEXT_TOP_K, temp=config.STT_TEXT_TEMP),
            audio_sampler=utils.Sampler(top_k=config.STT_AUDIO_TOP_K, temp=config.STT_AUDIO_TEMP),
            check=False,
        )

    def _audio_callback(self, indata, _frames, _time, _status):
        """Callback for sounddevice InputStream — pushes audio blocks to queue."""
        self._audio_queue.put(indata.copy())

    def _resample_24k_to_16k(self, audio_24k: np.ndarray) -> np.ndarray:
        """Resample 24kHz audio to 16kHz for Silero VAD using linear interpolation."""
        ratio = config.VAD_SAMPLE_RATE / config.SAMPLE_RATE  # 16000/24000 = 2/3
        target_len = int(len(audio_24k) * ratio)
        indices = np.linspace(0, len(audio_24k) - 1, target_len)
        return np.interp(indices, np.arange(len(audio_24k)), audio_24k)

    def listen_and_transcribe(self) -> str:
        """
        Listen to the microphone with VAD-gated transcription.

        Flow:
        1. Wait for VAD to detect speech (ignores background noise)
        2. Once speech starts, feed audio to STT
        3. When VAD detects silence for VAD_MIN_SILENCE_MS, stop and return transcript
        """
        if not self._is_loaded:
            raise RuntimeError("STT model not loaded. Call load() first.")

        self._reset_generator()
        self.vad.reset()
        other_codebooks = self._lm_config.other_codebooks

        # Clear any leftover audio
        while not self._audio_queue.empty():
            self._audio_queue.get()

        transcript_parts = []
        is_speaking = False
        silence_frames = 0
        speech_frames = 0
        vad_buffer = np.array([], dtype=np.float32)

        # Calculate silence threshold in terms of audio blocks
        # Each block is 80ms at 24kHz, so silence_ms / 80 = number of blocks
        silence_blocks_needed = int(config.VAD_MIN_SILENCE_MS / 80)

        self._listening = True

        with sd.InputStream(
            channels=config.CHANNELS,
            dtype="float32",
            samplerate=config.SAMPLE_RATE,
            blocksize=config.BLOCK_SIZE,
            callback=self._audio_callback,
        ):
            while self._listening:
                try:
                    block = self._audio_queue.get(timeout=0.5)
                except queue.Empty:
                    continue

                # Get mono audio
                audio_mono = block[:, 0] if block.ndim > 1 else block

                # ── VAD Processing ──────────────────────────────────
                # Resample to 16kHz for VAD
                audio_16k = self._resample_24k_to_16k(audio_mono)
                vad_buffer = np.concatenate([vad_buffer, audio_16k])

                # Process VAD in 512-sample chunks (required by Silero)
                speech_detected_in_block = False
                while len(vad_buffer) >= config.VAD_WINDOW_SIZE:
                    vad_chunk = vad_buffer[:config.VAD_WINDOW_SIZE]
                    vad_buffer = vad_buffer[config.VAD_WINDOW_SIZE:]

                    prob = self.vad.get_speech_prob(vad_chunk)
                    if prob >= config.VAD_THRESHOLD:
                        speech_detected_in_block = True

                # Update speech state
                if speech_detected_in_block:
                    if not is_speaking:
                        is_speaking = True
                        print("   🟢 Speech detected!", flush=True)
                    silence_frames = 0
                    speech_frames += 1
                elif is_speaking:
                    silence_frames += 1

                # ── STT Processing (only when speaking) ─────────────
                if is_speaking:
                    # Reshape for Mimi: (1, samples)
                    block_for_stt = audio_mono[None, :]

                    # Encode audio to tokens via Mimi
                    other_audio_tokens = self._audio_tokenizer.encode_step(block_for_stt[None, 0:1])
                    other_audio_tokens = mx.array(other_audio_tokens).transpose(0, 2, 1)[
                        :, :, :other_codebooks
                    ]

                    # Run through LM to get text token
                    text_token = self._gen.step(other_audio_tokens[0])
                    text_token = text_token[0].item()

                    # Decode text token
                    if text_token not in (0, 3):  # 0=pad, 3=special
                        piece = self._text_tokenizer.id_to_piece(text_token)
                        piece = piece.replace("▁", " ")
                        transcript_parts.append(piece)
                        print(piece, end="", flush=True)
                else:
                    # Even when not speaking, keep feeding silence to STT
                    # to maintain its internal state
                    block_for_stt = np.zeros((1, config.BLOCK_SIZE), dtype=np.float32)
                    other_audio_tokens = self._audio_tokenizer.encode_step(block_for_stt[None, 0:1])
                    other_audio_tokens = mx.array(other_audio_tokens).transpose(0, 2, 1)[
                        :, :, :other_codebooks
                    ]
                    self._gen.step(other_audio_tokens[0])

                # ── End-of-utterance detection ──────────────────────
                if is_speaking and silence_frames >= silence_blocks_needed and speech_frames > 3:
                    print("   🔴 End of speech", flush=True)
                    break

        transcript = "".join(transcript_parts).strip()
        if transcript:
            print()  # Newline after transcript
        return transcript

    def stop(self):
        """Stop listening."""
        self._listening = False
