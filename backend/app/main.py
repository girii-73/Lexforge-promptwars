"""FastAPI application entrypoint and dependency assembly."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agents.orchestrator import LexForgeOrchestrator
from app.api.middleware import (
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
    SlidingWindowRateLimiter,
)
from app.api.routes import ReportStore, router
from app.config import Settings, get_settings
from app.knowledge.corpus_adapter import KnowledgeCorpus, load_corpus
from app.llm.base import LLMProvider
from app.llm.cache import AnalysisLRUCache
from app.llm.gemini_provider import GeminiProvider
from app.llm.mock_provider import MockProvider


def _build_provider(settings: Settings) -> LLMProvider:
    if settings.provider_mode == "gemini":
        return GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )
    return MockProvider()


def create_app(
    settings: Settings | None = None,
    *,
    provider_override: LLMProvider | None = None,
    corpus_override: KnowledgeCorpus | None = None,
    allow_synthetic: bool = False,
) -> FastAPI:
    """Construct and wire a configured FastAPI application instance."""
    cfg = settings or get_settings()
    corpus = corpus_override or load_corpus(cfg, allow_synthetic=allow_synthetic)
    provider = provider_override or _build_provider(cfg)
    cache = AnalysisLRUCache(max_size=cfg.cache_max_size)
    orchestrator = LexForgeOrchestrator(
        corpus=corpus,
        provider=provider,
        settings=cfg,
        cache=cache,
    )
    rate_limiter = SlidingWindowRateLimiter(max_requests=cfg.rate_limit_rpm, window_seconds=60.0)
    report_store = ReportStore()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.settings = cfg
        application.state.corpus = corpus
        application.state.provider = provider
        application.state.cache = cache
        application.state.orchestrator = orchestrator
        application.state.rate_limiter = rate_limiter
        application.state.report_store = report_store
        yield

    application = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description="LexForge cross-jurisdictional multi-agent regulatory conflict resolver API.",
        lifespan=lifespan,
    )

    application.state.settings = cfg
    application.state.corpus = corpus
    application.state.provider = provider
    application.state.cache = cache
    application.state.orchestrator = orchestrator
    application.state.rate_limiter = rate_limiter
    application.state.report_store = report_store

    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(RateLimitMiddleware, limiter=rate_limiter)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    application.include_router(router)
    return application


app = create_app()
