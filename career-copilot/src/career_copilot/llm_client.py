"""
LLM client wrapper with provider abstraction.

Supports OpenAI, Anthropic, Google Gemini (via OpenAI-compatible endpoint), and compatible APIs.
Pins model version for reproducibility.
"""

import json
from typing import Any
from openai import OpenAI
from anthropic import Anthropic

from .config import get_config


class LLMClient:
    """Unified LLM client supporting multiple providers."""

    def __init__(self):
        self.config = get_config()
        self._openai_client: OpenAI | None = None
        self._anthropic_client: Anthropic | None = None
        self._init_clients()

    def _init_clients(self) -> None:
        """Initialize the appropriate clients based on provider."""
        provider = self.config.llm.provider
        api_key = self.config.llm.api_key
        model = self.config.llm.model

        if not api_key:
            raise ValueError(f"LLM_API_KEY not set for provider {provider}")

        # Initialize OpenAI client for OpenAI and compatible providers (including Gemini via OpenAI-compatible endpoint, Ollama)
        if provider in ("openai", "openrouter", "together", "groq", "gemini", "ollama"):
            base_urls = {
                "openai": None,
                "openrouter": "https://openrouter.ai/api/v1",
                "together": "https://api.together.xyz/v1",
                "groq": "https://api.groq.com/openai/v1",
                "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
                "ollama": "http://localhost:11434/v1",
            }
            # Ollama doesn't need a real API key
            ollama_api_key = "ollama" if provider == "ollama" else api_key
            self._openai_client = OpenAI(
                api_key=ollama_api_key,
                base_url=base_urls[provider],
                timeout=self.config.llm.timeout_seconds,
                max_retries=self.config.llm.max_retries,
            )

        # Initialize Anthropic client
        if provider == "anthropic":
            self._anthropic_client = Anthropic(
                api_key=api_key,
                timeout=self.config.llm.timeout_seconds,
                max_retries=self.config.llm.max_retries,
            )

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: dict[str, str] | None = None,
        model: str | None = None,
    ) -> Any:
        """Create a chat completion."""
        provider = self.config.llm.provider
        model = model or self.config.llm.model
        temperature = temperature if temperature is not None else self.config.llm.temperature
        max_tokens = max_tokens or self.config.llm.max_tokens

        if provider == "anthropic":
            return self._chat_anthropic(messages, model, temperature, max_tokens)

        # OpenAI-compatible (openai, gemini, groq, openrouter, together)
        return self._chat_openai_compatible(messages, model, temperature, max_tokens, response_format)

    def _chat_openai_compatible(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
        response_format: dict[str, str] | None,
    ) -> Any:
        """Handle OpenAI-compatible providers."""
        if self._openai_client is None:
            raise RuntimeError("OpenAI client not initialized")

        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        # Groq doesn't support response_format
        if response_format and self.config.llm.provider != "groq":
            kwargs["response_format"] = response_format

        return self._openai_client.chat.completions.create(**kwargs)

    def _chat_anthropic(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> Any:
        """Handle Anthropic API."""
        if self._anthropic_client is None:
            raise RuntimeError("Anthropic client not initialized")

        system_msg = next((m["content"] for m in messages if m["role"] == "system"), "")
        user_msgs = [m for m in messages if m["role"] != "system"]

        response = self._anthropic_client.messages.create(
            model=model,
            system=system_msg,
            messages=user_msgs,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        class AnthropicResponse:
            def __init__(self, content: str):
                self.choices = [type("Choice", (), {"message": type("Message", (), {"content": content})()})()]

        return AnthropicResponse(response.content[0].text)

    def get_model_info(self) -> dict[str, str]:
        """Get model identification for ledger."""
        return {
            "provider": self.config.llm.provider,
            "model": self.config.llm.model,
            "model_version": self.config.llm.model_version,
        }


# Global client instance
_llm_client: LLMClient | None = None


def get_llm_client() -> LLMClient:
    """Get the global LLM client instance."""
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client


def reset_llm_client() -> None:
    """Reset the global client (useful for testing)."""
    global _llm_client
    _llm_client = None