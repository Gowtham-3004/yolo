# Nova — Real-Time Voice AI Monorepo

Nova is a real-time conversational voice assistant with a Next.js frontend and a Python backend. It uses Kyutai STT, Silero VAD, and Qwen3 TTS for high-performance, low-latency interaction.

## Project Structure

```
yolo/
├── backend/            # Python Voice AI Core
│   ├── server.py       # FastAPI WebSocket Server
│   ├── stt.py          # Kyutai STT + Silero VAD
│   ├── tts.py          # Qwen3 TTS (Sentence Streaming)
│   ├── llm.py          # Groq/Ollama LLM Provider
│   ├── config.py       # Backend Settings
│   └── requirements.txt
│
└── frontend/           # Next.js Web UI
    ├── app/            # App Router (Dark UI)
    ├── components/     # VoiceOrb, ChatLog, Controls
    └── hooks/          # useVoiceChat (WebSocket + Mic)
```

## Getting Started

### 1. Backend Setup

```bash
cd backend
pip install -r requirements.txt
export GROQ_API_KEY="your_api_key"
python server.py
```

The backend runs on `http://localhost:8000`.

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` in your browser.

## Features

- **Real-Time Voice Streaming**: Bi-directional audio over WebSockets.
- **VAD-Gated Interaction**: Speech detection via Silero VAD (only processes audio when you speak).
- **Streaming TTS**: Sentence-level streaming synthesis for reduced latency.
- **Premium UI**: Animated glassmorphic Voice Orb reflecting AI states (Listening, Thinking, Speaking).
- **Customizable**: Change LLM provider (Groq/Ollama), TTS voices, and VAD sensitivity via CLI/env.
