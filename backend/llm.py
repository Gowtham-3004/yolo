"""
LLM Module — Conversational Response Generation

Supports Groq (cloud) and Ollama (local) as LLM providers.
Maintains conversation history for context-aware responses.
"""

import config


class ConversationLLM:
    """LLM-powered conversational response generator."""

    def __init__(self):
        self._provider = config.LLM_PROVIDER.lower()
        self._client = None
        self._history = []
        self._is_loaded = False

    def load(self):
        """Initialize the LLM client."""
        if self._is_loaded:
            return

        print(f"🧠  Initializing LLM ({self._provider})...")

        if self._provider == "groq":
            self._init_groq()
        elif self._provider == "ollama":
            self._init_ollama()
        else:
            raise ValueError(f"Unknown LLM provider: {self._provider}. Use 'groq' or 'ollama'.")

        # Initialize conversation history with system prompt
        self._history = [
            {"role": "system", "content": config.LLM_SYSTEM_PROMPT}
        ]

        self._is_loaded = True
        print("✅  LLM ready!")

    def _init_groq(self):
        """Initialize Groq client."""
        from groq import Groq

        api_key = config.GROQ_API_KEY
        if not api_key:
            raise ValueError(
                "GROQ_API_KEY not set. Export it: export GROQ_API_KEY='your-key-here'\n"
                "Get a free key at: https://console.groq.com/keys"
            )
        self._client = Groq(api_key=api_key)

    def _init_ollama(self):
        """Initialize Ollama client."""
        import ollama
        self._client = ollama.Client(host=config.OLLAMA_HOST)

    def get_response(self, user_text: str) -> str:
        """
        Generate a conversational response to the user's input.

        Args:
            user_text: The transcribed user speech.

        Returns:
            The LLM's response text.
        """
        if not self._is_loaded:
            raise RuntimeError("LLM not loaded. Call load() first.")

        # Add user message to history
        self._history.append({"role": "user", "content": user_text})

        try:
            if self._provider == "groq":
                response_text = self._call_groq()
            else:
                response_text = self._call_ollama()

            # Add assistant response to history
            self._history.append({"role": "assistant", "content": response_text})

            # Keep history manageable (last 20 messages + system prompt)
            if len(self._history) > 21:
                self._history = [self._history[0]] + self._history[-20:]

            return response_text

        except Exception as e:
            error_msg = f"Sorry, I had trouble thinking about that. Error: {e}"
            print(f"⚠️  LLM error: {e}")
            return error_msg

    def _call_groq(self) -> str:
        """Call Groq API."""
        response = self._client.chat.completions.create(
            model=config.GROQ_MODEL,
            messages=self._history,
            max_tokens=config.LLM_MAX_TOKENS,
            temperature=0.7,
        )
        return response.choices[0].message.content.strip()

    def _call_ollama(self) -> str:
        """Call Ollama API."""
        response = self._client.chat(
            model=config.OLLAMA_MODEL,
            messages=self._history,
            options={"num_predict": config.LLM_MAX_TOKENS, "temperature": 0.7},
        )
        return response["message"]["content"].strip()

    def reset(self):
        """Clear conversation history."""
        self._history = [
            {"role": "system", "content": config.LLM_SYSTEM_PROMPT}
        ]
