"""
FastAPI WebSocket Server — Bridge between browser and voice AI pipeline.

Handles bidirectional audio streaming:
- Receives PCM audio from browser mic → STT + VAD → transcription
- Sends events: status updates, transcriptions, LLM responses, TTS audio
"""

import asyncio
import base64
import json
import struct
import threading
import time
import queue

import numpy as np
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

import config
from stt import StreamingSTT
from tts import TextToSpeech
from llm import ConversationLLM

app = FastAPI(title="Nova Voice AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global model instances (loaded once)
stt_engine: StreamingSTT | None = None
tts_engine: TextToSpeech | None = None
llm_engine: ConversationLLM | None = None
models_loaded = False


def load_models():
    """Load all AI models (called once at startup)."""
    global stt_engine, tts_engine, llm_engine, models_loaded

    if models_loaded:
        return

    print("🚀  Loading models...")
    stt_engine = StreamingSTT()
    stt_engine.load()

    tts_engine = TextToSpeech()
    tts_engine.load()

    llm_engine = ConversationLLM()
    llm_engine.load()

    models_loaded = True
    print("✅  All models ready!")


@app.on_event("startup")
async def startup():
    """Load models in background thread on startup."""
    thread = threading.Thread(target=load_models, daemon=True)
    thread.start()


@app.get("/health")
async def health():
    return {"status": "ok", "models_loaded": models_loaded}


@app.websocket("/ws/voice")
async def voice_websocket(websocket: WebSocket):
    """
    WebSocket endpoint for real-time voice conversation.

    Protocol (JSON messages):
    Client → Server:
        {"type": "audio", "data": "<base64 PCM float32 24kHz mono>"}
        {"type": "start_listening"}
        {"type": "stop_listening"}

    Server → Client:
        {"type": "status", "state": "idle|listening|transcribing|thinking|speaking"}
        {"type": "transcription", "text": "..."}
        {"type": "llm_response", "text": "..."}
        {"type": "audio", "data": "<base64 PCM float32>", "sample_rate": 24000}
        {"type": "speech_detected", "active": true|false}
        {"type": "error", "message": "..."}
    """
    await websocket.accept()

    if not models_loaded:
        await websocket.send_json({"type": "status", "state": "loading"})
        while not models_loaded:
            await asyncio.sleep(0.5)

    await websocket.send_json({"type": "status", "state": "idle"})

    # Per-connection state
    audio_queue = queue.Queue()
    is_listening = False
    connection_active = True

    async def send_json(data: dict):
        """Send JSON safely."""
        try:
            if connection_active:
                await websocket.send_json(data)
        except Exception:
            pass

    def process_voice_pipeline(audio_data_list: list[np.ndarray], loop: asyncio.AbstractEventLoop):
        """Run STT → LLM → TTS in a background thread."""
        try:
            # Concatenate all audio chunks
            if not audio_data_list:
                return

            full_audio = np.concatenate(audio_data_list)

            # ── STT: Transcribe ──
            asyncio.run_coroutine_threadsafe(
                send_json({"type": "status", "state": "transcribing"}), loop
            )

            # Feed audio through STT (process as if from file)
            import mlx.core as mx

            stt_engine._reset_generator()
            stt_engine.vad.reset()
            other_codebooks = stt_engine._lm_config.other_codebooks

            transcript_parts = []
            block_size = config.BLOCK_SIZE

            for i in range(0, len(full_audio), block_size):
                chunk = full_audio[i:i + block_size]
                if len(chunk) < block_size:
                    chunk = np.pad(chunk, (0, block_size - len(chunk)))

                block = chunk[None, :]
                other_audio_tokens = stt_engine._audio_tokenizer.encode_step(block[None, 0:1])
                other_audio_tokens = mx.array(other_audio_tokens).transpose(0, 2, 1)[
                    :, :, :other_codebooks
                ]

                text_token = stt_engine._gen.step(other_audio_tokens[0])
                text_token = text_token[0].item()

                if text_token not in (0, 3):
                    piece = stt_engine._text_tokenizer.id_to_piece(text_token)
                    piece = piece.replace("▁", " ")
                    transcript_parts.append(piece)

            transcript = "".join(transcript_parts).strip()

            if not transcript:
                asyncio.run_coroutine_threadsafe(
                    send_json({"type": "status", "state": "idle"}), loop
                )
                return

            asyncio.run_coroutine_threadsafe(
                send_json({"type": "transcription", "text": transcript}), loop
            )

            # ── LLM: Generate response ──
            asyncio.run_coroutine_threadsafe(
                send_json({"type": "status", "state": "thinking"}), loop
            )

            response = llm_engine.get_response(transcript)
            asyncio.run_coroutine_threadsafe(
                send_json({"type": "llm_response", "text": response}), loop
            )

            # ── TTS: Synthesize and send audio ──
            asyncio.run_coroutine_threadsafe(
                send_json({"type": "status", "state": "speaking"}), loop
            )

            import torch
            from tts import split_into_sentences

            sentences = split_into_sentences(response) if config.TTS_STREAMING else [response]

            for sentence in sentences:
                if not connection_active:
                    break

                gen_kwargs = {
                    "text": sentence,
                    "language": config.TTS_LANGUAGE,
                    "speaker": config.TTS_SPEAKER,
                }
                if config.TTS_INSTRUCT:
                    gen_kwargs["instruct"] = config.TTS_INSTRUCT

                wavs, sr = tts_engine._model.generate_custom_voice(**gen_kwargs)
                audio = wavs[0]
                if isinstance(audio, torch.Tensor):
                    audio = audio.cpu().numpy()

                # Normalize
                max_val = np.max(np.abs(audio))
                if max_val > 0:
                    audio = audio / max_val * 0.9

                # Send as base64 PCM
                audio_bytes = audio.astype(np.float32).tobytes()
                audio_b64 = base64.b64encode(audio_bytes).decode("ascii")

                asyncio.run_coroutine_threadsafe(
                    send_json({
                        "type": "audio",
                        "data": audio_b64,
                        "sample_rate": int(sr),
                    }), loop
                )

            asyncio.run_coroutine_threadsafe(
                send_json({"type": "status", "state": "idle"}), loop
            )

        except Exception as e:
            print(f"Pipeline error: {e}")
            asyncio.run_coroutine_threadsafe(
                send_json({"type": "error", "message": str(e)}), loop
            )
            asyncio.run_coroutine_threadsafe(
                send_json({"type": "status", "state": "idle"}), loop
            )

    # Audio buffer for collecting speech
    audio_buffer: list[np.ndarray] = []
    vad_silence_counter = 0
    speech_active = False
    speech_started = False

    loop = asyncio.get_event_loop()

    try:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            msg_type = msg.get("type")

            if msg_type == "start_listening":
                is_listening = True
                audio_buffer.clear()
                vad_silence_counter = 0
                speech_active = False
                speech_started = False
                stt_engine.vad.reset()
                await send_json({"type": "status", "state": "listening"})

            elif msg_type == "stop_listening":
                is_listening = False
                if audio_buffer:
                    # Process collected audio
                    thread = threading.Thread(
                        target=process_voice_pipeline,
                        args=(audio_buffer.copy(), loop),
                        daemon=True,
                    )
                    thread.start()
                    audio_buffer.clear()

            elif msg_type == "audio" and is_listening:
                # Decode base64 PCM audio
                audio_bytes = base64.b64decode(msg["data"])
                audio_np = np.frombuffer(audio_bytes, dtype=np.float32)

                # VAD check
                audio_16k = stt_engine._resample_24k_to_16k(audio_np)
                vad_window = config.VAD_WINDOW_SIZE
                for j in range(0, len(audio_16k) - vad_window + 1, vad_window):
                    chunk_16k = audio_16k[j:j + vad_window]
                    prob = stt_engine.vad.get_speech_prob(chunk_16k)

                    if prob >= config.VAD_THRESHOLD:
                        if not speech_active:
                            speech_active = True
                            speech_started = True
                            await send_json({"type": "speech_detected", "active": True})
                        vad_silence_counter = 0
                    elif speech_active:
                        vad_silence_counter += 1

                # Buffer audio
                audio_buffer.append(audio_np)

                # Auto-stop on silence
                silence_blocks_needed = int(config.VAD_MIN_SILENCE_MS / 80)
                if speech_started and vad_silence_counter >= silence_blocks_needed:
                    is_listening = False
                    await send_json({"type": "speech_detected", "active": False})

                    thread = threading.Thread(
                        target=process_voice_pipeline,
                        args=(audio_buffer.copy(), loop),
                        daemon=True,
                    )
                    thread.start()
                    audio_buffer.clear()
                    speech_active = False
                    speech_started = False

    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as e:
        print(f"WebSocket error: {e}")
    finally:
        connection_active = False


if __name__ == "__main__":
    uvicorn.run(
        "server:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info",
    )
