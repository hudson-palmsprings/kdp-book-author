"""LLM client with Groq as primary and Ollama as offline fallback."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config import GROQ_MODEL, OLLAMA_MODEL, OLLAMA_BASE_URL


class LLMClient:
    """
    Chat completion client.
    Primary: Groq API (llama-3.3-70b-versatile) — fast, free tier, cloud.
    Fallback: Ollama local server — private, offline, no API cost.
    """

    def __init__(self):
        self._groq_client = None
        self._groq_available = bool(os.getenv("GROQ_API_KEY"))
        self._active_backend = "Groq" if self._groq_available else "Ollama"

    def _get_groq(self):
        if self._groq_client is None:
            from groq import Groq
            self._groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        return self._groq_client

    def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
        """Send messages and return the assistant reply as a string."""
        if self._groq_available:
            try:
                return self._chat_groq(messages, temperature)
            except Exception as groq_err:
                # Rate-limit or network error — try Ollama
                try:
                    result = self._chat_ollama(messages, temperature)
                    self._active_backend = "Ollama (Groq fallback)"
                    return result
                except Exception as ollama_err:
                    raise RuntimeError(
                        f"Both backends failed.\n"
                        f"Groq error: {groq_err}\n"
                        f"Ollama error: {ollama_err}"
                    ) from ollama_err

        try:
            return self._chat_ollama(messages, temperature)
        except Exception as e:
            err_msg = str(e).lower()
            if "connection" in err_msg or "refused" in err_msg:
                raise RuntimeError(
                    "Ollama is not running and no GROQ_API_KEY is set.\n"
                    "Options:\n"
                    "  1. Get a free Groq key at https://console.groq.com and add it to .env\n"
                    "  2. Start Ollama: run 'ollama serve' then 'ollama pull llama3.2:3b'"
                ) from e
            raise

    def _chat_groq(self, messages: list[dict], temperature: float) -> str:
        response = self._get_groq().chat.completions.create(
            model=GROQ_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=4096,
        )
        return response.choices[0].message.content

    def _chat_ollama(self, messages: list[dict], temperature: float) -> str:
        import ollama
        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=messages,
            options={"temperature": temperature},
        )
        return response.message.content

    def get_active_backend(self) -> str:
        return self._active_backend
