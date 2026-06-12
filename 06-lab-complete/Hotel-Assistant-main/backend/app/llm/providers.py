"""Optional LLM provider clients.

The deterministic retrieval layer is the source of truth. These clients only
rewrite grounded context into a friendlier answer when API keys and SDKs exist.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class LLMClient(Protocol):
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Generate a final response from grounded context."""


@dataclass(slots=True)
class OpenAIClient:
    api_key: str
    model: str
    timeout: float = 30.0

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError("OpenAI SDK is not installed. Run: pip install openai") from exc

        client = OpenAI(api_key=self.api_key, timeout=self.timeout)
        response = client.responses.create(
            model=self.model,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_output_tokens=900,
        )
        text = getattr(response, "output_text", None)
        if text:
            return text.strip()

        output = getattr(response, "output", []) or []
        chunks: list[str] = []
        for item in output:
            for content in getattr(item, "content", []) or []:
                value = getattr(content, "text", None)
                if value:
                    chunks.append(value)
        return "\n".join(chunks).strip()


@dataclass(slots=True)
class GoogleClient:
    api_key: str
    model: str
    timeout: float = 30.0

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        try:
            from google import genai
        except ImportError as exc:
            raise RuntimeError("Google GenAI SDK is not installed. Run: pip install google-genai") from exc

        client = genai.Client(api_key=self.api_key)
        response = client.models.generate_content(
            model=self.model,
            contents=f"{system_prompt}\n\n{user_prompt}",
        )
        text = getattr(response, "text", None)
        if text:
            return text.strip()
        return str(response).strip()


class NoopClient:
    """Provider used when LLM generation is disabled or unavailable."""

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        raise RuntimeError("LLM generation is disabled.")


def build_llm_client(
    provider: str,
    openai_api_key: str | None,
    openai_model: str,
    google_api_key: str | None,
    google_model: str,
    timeout: float = 30.0,
) -> LLMClient | None:
    normalized = (provider or "none").strip().lower()
    if normalized == "openai" and openai_api_key:
        return OpenAIClient(api_key=openai_api_key, model=openai_model, timeout=timeout)
    if normalized in {"google", "gemini"} and google_api_key:
        return GoogleClient(api_key=google_api_key, model=google_model, timeout=timeout)
    return None
