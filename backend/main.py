"""
Nova — Real-Time Conversational Voice AI

Entry point for the voice assistant that uses:
  - Kyutai STT (stt-2.6b-en) for streaming speech-to-text
  - Silero VAD for voice activity detection
  - Qwen3 TTS (CustomVoice) for text-to-speech synthesis (sentence streaming)
  - Groq/Ollama LLM for conversational responses

Usage:
    python main.py                          # Default (Groq LLM)
    python main.py --llm ollama             # Use Ollama instead
    python main.py --speaker Vivian         # Different TTS voice
    python main.py --instruct "Very calm."  # Voice style instruction
    python main.py --no-streaming           # Disable sentence-level TTS streaming
    python main.py --vad-threshold 0.6      # Adjust VAD sensitivity
"""

import argparse
import sys

import config
from conversation import VoiceConversation


def main():
    parser = argparse.ArgumentParser(
        description="Nova — Real-Time Conversational Voice AI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--llm",
        choices=["groq", "ollama"],
        default=None,
        help="LLM provider (default: from GROQ_API_KEY env or 'groq')",
    )
    parser.add_argument(
        "--speaker",
        type=str,
        default=None,
        help="TTS speaker voice (default: Ryan)",
    )
    parser.add_argument(
        "--language",
        type=str,
        default=None,
        help="TTS language (default: English)",
    )
    parser.add_argument(
        "--instruct",
        type=str,
        default=None,
        help="TTS voice style instruction (e.g., 'Very calm.', 'Excited and energetic.')",
    )
    parser.add_argument(
        "--groq-model",
        type=str,
        default=None,
        help="Groq model name (default: llama-3.3-70b-versatile)",
    )
    parser.add_argument(
        "--ollama-model",
        type=str,
        default=None,
        help="Ollama model name (default: llama3.2)",
    )
    parser.add_argument(
        "--no-streaming",
        action="store_true",
        help="Disable sentence-level TTS streaming",
    )
    parser.add_argument(
        "--vad-threshold",
        type=float,
        default=None,
        help="VAD speech detection threshold 0.0-1.0 (default: 0.5, lower = more sensitive)",
    )

    args = parser.parse_args()

    # Override config with CLI args
    if args.llm:
        config.LLM_PROVIDER = args.llm
    if args.speaker:
        config.TTS_SPEAKER = args.speaker
    if args.language:
        config.TTS_LANGUAGE = args.language
    if args.instruct:
        config.TTS_INSTRUCT = args.instruct
    if args.groq_model:
        config.GROQ_MODEL = args.groq_model
    if args.ollama_model:
        config.OLLAMA_MODEL = args.ollama_model
    if args.no_streaming:
        config.TTS_STREAMING = False
    if args.vad_threshold is not None:
        config.VAD_THRESHOLD = args.vad_threshold

    # Create and run
    voice_ai = VoiceConversation()

    try:
        voice_ai.setup()
        voice_ai.run()
    except KeyboardInterrupt:
        print("\n👋  Goodbye!")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌  Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
