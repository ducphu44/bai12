"""HTTP controllers for the hotel assistant backend."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.chatbot.assistant import HotelAssistantAgent
from app.core.config import Settings, get_settings
from app.core.model_registry import ModelRegistry
from app.llm.providers import build_llm_client
from app.schemas.chat import ChatRequest, ChatResponse, HealthResponse
from app.services.data_loader import HotelDataStore
from app.services.retrieval import HotelRetriever

router = APIRouter()


def get_store(settings: Settings = Depends(get_settings)) -> HotelDataStore:
    return HotelDataStore(settings.data_dir)


def build_agent(request: ChatRequest, settings: Settings, store: HotelDataStore) -> HotelAssistantAgent:
    provider = settings.llm_provider if request.provider == "default" else request.provider
    if provider == "none" or not settings.llm_enabled:
        client = None
    else:
        openai_model = request.model if provider == "openai" and request.model else settings.openai_model
        google_model = request.model if provider == "google" and request.model else settings.google_model
        client = build_llm_client(
            provider=provider,
            openai_api_key=settings.openai_api_key,
            openai_model=openai_model,
            google_api_key=settings.google_api_key,
            google_model=google_model,
            timeout=settings.request_timeout_seconds,
        )
    return HotelAssistantAgent(HotelRetriever(store), client)


@router.get("/health", response_model=HealthResponse)
def health(
    settings: Settings = Depends(get_settings),
    store: HotelDataStore = Depends(get_store),
) -> HealthResponse:
    return HealthResponse(status="ok", app_name=settings.app_name, data=store.summary())


@router.post("/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    settings: Settings = Depends(get_settings),
    store: HotelDataStore = Depends(get_store),
) -> ChatResponse:
    agent = build_agent(request, settings, store)
    result = agent.answer(
        request.message,
        session_id=request.session_id,
        response_language=None if request.response_language == "auto" else request.response_language,
    )
    return ChatResponse(
        answer=result.answer,
        language=result.language,
        intents=result.intents,
        confidence=result.confidence,
        used_llm=result.used_llm,
        sources=result.sources,
        cards=result.cards,
        debug=result.retrieval if request.include_debug else None,
    )


@router.get("/models")
def models(
    live: bool = Query(False, description="Also query provider APIs if API keys and SDKs are available."),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    return ModelRegistry(settings).list_models(include_live=live)


@router.get("/data/summary")
def data_summary(store: HotelDataStore = Depends(get_store)) -> dict[str, object]:
    return store.summary()
