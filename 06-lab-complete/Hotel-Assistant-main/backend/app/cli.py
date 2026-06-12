"""Small CLI for local smoke testing."""

from __future__ import annotations

import argparse

from app.chatbot.assistant import HotelAssistantAgent
from app.core.config import get_settings
from app.llm.providers import build_llm_client
from app.services.data_loader import HotelDataStore
from app.services.retrieval import HotelRetriever


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask the HotelInfo Assistant from the terminal.")
    parser.add_argument("message", nargs="+", help="User question")
    parser.add_argument("--provider", choices=["none", "openai", "google"], default=None)
    parser.add_argument("--model", default=None)
    args = parser.parse_args()

    settings = get_settings()
    provider = args.provider or settings.llm_provider
    model = args.model
    client = None
    if provider != "none" and settings.llm_enabled:
        client = build_llm_client(
            provider=provider,
            openai_api_key=settings.openai_api_key,
            openai_model=model or settings.openai_model,
            google_api_key=settings.google_api_key,
            google_model=model or settings.google_model,
            timeout=settings.request_timeout_seconds,
        )

    store = HotelDataStore(settings.data_dir)
    agent = HotelAssistantAgent(HotelRetriever(store), client)
    result = agent.answer(" ".join(args.message))
    print(result.answer)


if __name__ == "__main__":
    main()
