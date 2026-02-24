"""
Configuration for the real-time conversational voice AI.
"""

import os

# ─── Audio Settings ──────────────────────────────────────────────────────────
SAMPLE_RATE = 24000          # 24kHz required by Kyutai STT / Mimi
BLOCK_SIZE = 1920            # 80ms chunks (1920 samples @ 24kHz)
CHANNELS = 1                 # Mono audio

# ─── STT Settings (Kyutai) ───────────────────────────────────────────────────
STT_HF_REPO = "kyutai/stt-2.6b-en"       # English-only, 2.6B params
STT_MLX_REPO = "kyutai/stt-2.6b-en-mlx"  # MLX variant for Mac
STT_MAX_STEPS = 8192                       # Max decoding steps
STT_TEXT_TOP_K = 25
STT_TEXT_TEMP = 0.0
STT_AUDIO_TOP_K = 250
STT_AUDIO_TEMP = 0.8

# Silence detection: after this many consecutive empty frames, consider speech done
SILENCE_THRESHOLD_FRAMES = 20  # ~1.6 seconds of no text output

# ─── VAD Settings (Silero) ──────────────────────────────────────────────────
VAD_THRESHOLD = 0.5            # Speech probability threshold (0.0-1.0)
VAD_MIN_SILENCE_MS = 1200      # Minimum silence duration (ms) to consider speech ended
VAD_SPEECH_PAD_MS = 300        # Padding added to speech start/end (ms)
VAD_SAMPLE_RATE = 16000        # Silero VAD operates at 16kHz
VAD_WINDOW_SIZE = 512          # Silero VAD chunk size for 16kHz (must be 512)

# ─── TTS Settings (Qwen3) ───────────────────────────────────────────────────
TTS_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
TTS_SPEAKER = "Ryan"           # Male English speaker
TTS_LANGUAGE = "English"
TTS_INSTRUCT = ""              # Optional voice style instruction (e.g., "Very calm.")
TTS_STREAMING = True           # Enable sentence-level streaming (speak while generating next)

# ─── LLM Settings ───────────────────────────────────────────────────────────
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")  # "groq" or "ollama"

# Groq settings
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = "llama-3.3-70b-versatile"

# Ollama settings
OLLAMA_MODEL = "qwen3:8b"
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# LLM conversation settings
LLM_MAX_TOKENS = 150  # Keep responses short for voice
LLM_SYSTEM_PROMPT = """You are a friendly, helpful voice assistant having a real-time conversation.
Keep your responses concise and conversational — ideally 1-3 sentences.
Speak naturally as if talking to a friend. Avoid bullet points, numbered lists, or markdown formatting.
Never use special characters, emojis, or code blocks in your responses.
If asked your name, say you are Nova, a voice AI assistant."""
