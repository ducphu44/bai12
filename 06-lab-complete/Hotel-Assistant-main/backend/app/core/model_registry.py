"""Model selection helpers for OpenAI and Google providers."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings


DEFAULT_OPENAI_MODELS = [
    {
        "id": "gpt-5.5",
        "label": "GPT-5.5",
        "provider": "openai",
        "recommended_for": "Grounded assistants, complex retrieval, polished customer-facing answers.",
        "source": "OpenAI latest model docs fetched 2026-06-04.",
    },
    {
        "id": "gpt-5.4",
        "label": "GPT-5.4",
        "provider": "openai",
        "recommended_for": "High-quality reasoning fallback if your account uses this family.",
        "source": "Configured fallback list.",
    },
    {
        "id": "gpt-5.2",
        "label": "GPT-5.2",
        "provider": "openai",
        "recommended_for": "Reasoning-capable fallback for older projects.",
        "source": "Configured fallback list.",
    },
    {
        "id": "gpt-4.1",
        "label": "GPT-4.1",
        "provider": "openai",
        "recommended_for": "General text and structured-output compatibility.",
        "source": "Configured fallback list.",
    },
    {
        "id": "gpt-4.1-mini",
        "label": "GPT-4.1 Mini",
        "provider": "openai",
        "recommended_for": "Lower-latency/lower-cost development checks.",
        "source": "Configured fallback list.",
    },
]

DEFAULT_GOOGLE_MODELS = [
    {
        "id": "gemini-2.5-pro",
        "label": "Gemini 2.5 Pro",
        "provider": "google",
        "recommended_for": "Harder reasoning, long context, complex comparisons.",
        "source": "Google AI Gemini model docs checked 2026-06-04.",
    },
    {
        "id": "gemini-2.5-flash",
        "label": "Gemini 2.5 Flash",
        "provider": "google",
        "recommended_for": "Balanced latency/cost for chatbot Q&A.",
        "source": "Google AI Gemini model docs checked 2026-06-04.",
    },
    {
        "id": "gemini-2.5-flash-lite",
        "label": "Gemini 2.5 Flash-Lite",
        "provider": "google",
        "recommended_for": "Fast, cost-efficient development and high-throughput checks.",
        "source": "Google AI Gemini model docs checked 2026-06-04.",
    },
]


@dataclass(slots=True)
class ModelRegistry:
    settings: Settings

    def configured_models(self) -> dict[str, list[dict[str, str]]]:
        return {
            "openai": self._with_env_choices(DEFAULT_OPENAI_MODELS, self.settings.openai_model_choices, "openai"),
            "google": self._with_env_choices(DEFAULT_GOOGLE_MODELS, self.settings.google_model_choices, "google"),
        }

    def selected(self) -> dict[str, str]:
        return {
            "provider": self.settings.llm_provider,
            "openai_model": self.settings.openai_model,
            "google_model": self.settings.google_model,
            "llm_enabled": str(self.settings.llm_enabled),
        }

    def list_models(self, include_live: bool = False) -> dict[str, object]:
        data: dict[str, object] = {
            "selected": self.selected(),
            "configured": self.configured_models(),
            "live": {},
            "notes": [
                "Configured lists come from .env and safe defaults.",
                "Live lists require valid provider API keys and installed SDKs.",
            ],
        }
        if include_live:
            data["live"] = {
                "openai": self._list_openai_live(),
                "google": self._list_google_live(),
            }
        return data

    def _with_env_choices(
        self,
        defaults: list[dict[str, str]],
        choices: list[str],
        provider: str,
    ) -> list[dict[str, str]]:
        by_id = {item["id"]: dict(item) for item in defaults}
        for model_id in choices:
            by_id.setdefault(
                model_id,
                {
                    "id": model_id,
                    "label": model_id,
                    "provider": provider,
                    "recommended_for": "Configured in .env.",
                    "source": "OPENAI_MODEL_CHOICES/GOOGLE_MODEL_CHOICES",
                },
            )
        return list(by_id.values())

    def _list_openai_live(self) -> dict[str, object]:
        if not self.settings.openai_api_key:
            return {"available": False, "error": "OPENAI_API_KEY is not set."}
        try:
            from openai import OpenAI

            client = OpenAI(api_key=self.settings.openai_api_key)
            models = client.models.list()
            ids = sorted(item.id for item in models.data)
            return {"available": True, "models": ids}
        except Exception as exc:
            return {"available": False, "error": str(exc)}

    def _list_google_live(self) -> dict[str, object]:
        if not self.settings.google_api_key:
            return {"available": False, "error": "GOOGLE_API_KEY is not set."}
        try:
            from google import genai

            client = genai.Client(api_key=self.settings.google_api_key)
            models = client.models.list()
            ids = sorted(getattr(model, "name", str(model)) for model in models)
            return {"available": True, "models": ids}
        except Exception as exc:
            return {"available": False, "error": str(exc)}
