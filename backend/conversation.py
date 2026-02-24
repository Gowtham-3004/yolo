"""
Conversation Orchestrator — Main Conversation Loop

Coordinates the STT → LLM → TTS pipeline for real-time voice interaction.
"""

import signal
import sys
import time

from stt import StreamingSTT
from tts import TextToSpeech
from llm import ConversationLLM
import config


class VoiceConversation:
    """Orchestrates real-time voice conversation: Listen → Think → Speak → Repeat."""

    def __init__(self):
        self.stt = StreamingSTT()
        self.tts = TextToSpeech()
        self.llm = ConversationLLM()
        self._running = False

    def setup(self):
        """Load all models."""
        print("=" * 60)
        print("  🚀  Nova — Real-Time Voice AI")
        print("  Kyutai STT + Silero VAD + Qwen3 TTS + LLM")
        print("=" * 60)
        print()

        start = time.time()
        self.stt.load()
        print()
        self.tts.load()
        print()
        self.llm.load()
        print()

        elapsed = time.time() - start
        print(f"✅  All models loaded in {elapsed:.1f}s")
        print(f"   VAD threshold: {config.VAD_THRESHOLD}")
        streaming_status = "ON (sentence-level)" if config.TTS_STREAMING else "OFF"
        print(f"   TTS streaming: {streaming_status}")
        print()

    def run(self):
        """Start the conversation loop."""
        self._running = True

        # Handle Ctrl+C gracefully
        def signal_handler(sig, frame):
            print("\n\n👋  Goodbye! Shutting down...")
            self._running = False
            self.tts.stop()
            self.stt.stop()
            sys.exit(0)

        signal.signal(signal.SIGINT, signal_handler)

        print("=" * 60)
        print("  🎙️  Start speaking! I'm listening...")
        print("  Press Ctrl+C to quit")
        print("=" * 60)
        print()

        # Speak a greeting
        self.tts.speak("Hello! I'm Nova, your voice assistant. How can I help you today?")
        print()

        while self._running:
            try:
                # ── Phase 1: Listen ────────────────────────────────────
                print("👂  Listening...")
                user_text = self.stt.listen_and_transcribe()

                if not user_text:
                    print("   (no speech detected, listening again...)")
                    continue

                print(f"\n📝  You said: \"{user_text}\"")

                # Check for exit commands
                if user_text.lower().strip() in ("quit", "exit", "goodbye", "bye", "stop"):
                    self.tts.speak("Goodbye! It was nice talking to you.")
                    print("\n👋  Goodbye!")
                    break

                # ── Phase 2: Think ─────────────────────────────────────
                print("🧠  Thinking...")
                response = self.llm.get_response(user_text)
                print(f"💬  Nova: \"{response}\"")

                # ── Phase 3: Speak ─────────────────────────────────────
                print("🔊  Speaking...")
                self.tts.speak(response)
                print()

            except KeyboardInterrupt:
                print("\n\n👋  Goodbye!")
                break
            except Exception as e:
                print(f"\n⚠️  Error: {e}")
                print("   Recovering and continuing...\n")
                continue
