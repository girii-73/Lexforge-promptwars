"""Efficiency benchmark test: 5-jurisdiction mock analysis must run well under 10s."""

from __future__ import annotations

import time

import pytest
from app.agents.orchestrator import LexForgeOrchestrator
from app.config import Settings
from app.knowledge.loader import load_corpus
from app.llm.cache import AnalysisLRUCache
from app.llm.mock_provider import MockProvider
from app.models.analysis import AnalysisRequest
from app.models.jurisdiction import Sector


@pytest.mark.asyncio
async def test_five_jurisdiction_mock_analysis_under_10_seconds() -> None:
    corpus = load_corpus()
    orchestrator = LexForgeOrchestrator(
        corpus=corpus,
        provider=MockProvider(),
        settings=Settings(),
        cache=AnalysisLRUCache(),
    )
    req = AnalysisRequest(
        feature_description=(
            "AI-powered customer support assistant that records voice calls, detects customer emotion, "
            "stores transcripts for 5 years, shares data with a US analytics vendor, and is available "
            "to users aged 13+ in the EU, California, India, UK, and China."
        ),
        jurisdictions=["EU", "US", "IN", "UK", "CN"],
        sector=Sector.AI,
    )

    started = time.perf_counter()
    report = await orchestrator.analyze(req)
    elapsed = time.perf_counter() - started

    assert len(report.jurisdictions) == 5
    assert len(report.conflicts) == 5
    assert elapsed < 10.0, f"5-jurisdiction analysis took {elapsed:.2f}s (limit 10.0s)"
