# Nova Voice AI Workflow

This document outlines the end-to-end workflow of the Nova voice assistant, from audio capture to AI response synthesis.

## 1. System Architecture Overview

Nova uses a decoupled architecture with a Next.js frontend and a FastAPI backend. Communications happen over a persistent WebSocket connection for low-latency bidirectional streaming.

### Core Stack:

- **Frontend**: Next.js, Radix UI, Lucide Icons, Glassmorphism CSS.
- **Backend**: FastAPI (Python).
- **STT**: Kyutai (Moshi/Mimi-based) / Whisper.
- **VAD**: Silero VAD (Voice Activity Detection).
- **LLM**: Groq (Llama 3) / Ollama.
- **TTS**: Qwen3 / OpenAI / Edge TTS.

---

## 2. Interaction Workflow

### A. Audio Capture & VAD (Client -> Server)

1. **Microphone Access**: The browser captures raw PCM audio (1 channel, 24kHz or 16kHz).
2. **Streaming**: Audio chunks are base64-encoded and sent to the backend via `/ws/voice`.
3. **Activity Detection**: The backend runs **Silero VAD** on incoming chunks to determine if the user is speaking.
4. **Buffering**: Audio is buffered while `speech_active` is true.

### B. Intelligent Processing (Server)

Once silence is detected (or the user stops manually):

1. **STT (Speech-to-Text)**: The buffered audio is processed by the **STT Engine** to produce a text transcript.
2. **LLM (Large Language Model)**: The transcript is sent to the **LLM Provider** (e.g., Groq) to generate a conversational response.
3. **TTS (Text-to-Speech)**: The LLM output is streamed to the **TTS Engine**.
   - _Optimization_: The text is split into sentences to allow "streaming playback" where the first sentence is synthesized and sent while the second is still being processed.

### C. Synthesis & Playback (Server -> Client)

1. **Audio Streaming**: Synthesized audio chunks are sent back as base64 PCM data.
2. **Queueing**: The frontend queues these chunks in a playback buffer.
3. **State Sync**: The backend sends status updates (`thinking`, `speaking`, `idle`) to sync the **Voice Orb** animation in the UI.

---

## 3. Developer Workflow

### Environment Setup

1. **Backend**:
   - Create a virtual environment: `python -m venv .venv`
   - Install dependencies: `pip install -r backend/requirements.txt`
   - Set API keys in `backend/config.py` or as env vars.
2. **Frontend**:
   - Install dependencies: `cd frontend && npm install`

### Local Development

1. Start the backend: `python backend/server.py`
2. Start the frontend: `npm run dev` (in `frontend/`)
3. Access `http://localhost:3000`.

### Debugging

- **WebSocket Logs**: Check the browser console and backend terminal for "type" messages.
- **Audio Quality**: Ensure `config.py` sample rates match the frontend `useVoiceChat` hook.
