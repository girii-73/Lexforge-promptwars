"""Efficiency benchmark test: full multi-jurisdiction analysis on starter corpus under 10s."""

from __future__ import annotations

import time

import pytest
from app.agents.orchestrator import LexForgeOrchestrator
from app.config import Settings
from app.knowledge.corpus_adapter import load_corpus
from app.llm.cache import AnalysisLRUCache
from app.llm.mock_provider import MockProvider
from app.models.analysis import AnalysisRequest


@pytest.mark.asyncio
async def test_multi_jurisdiction_starter_corpus_benchmark_under_10_seconds() -> None:
    cfg = Settings()
    corpus = load_corpus(cfg)
    orchestrator = LexForgeOrchestrator(
        corpus=corpus,
        provider=MockProvider(),
        settings=cfg,
        cache=AnalysisLRUCache(),
    )
    preset = corpus.presets[0]
    req = AnalysisRequest(
        feature_description=preset.feature_description,
        jurisdictions=preset.jurisdictions,
        sector=preset.sector,
    )

    started = time.perf_counter()
    report = await orchestrator.analyze(req)
    elapsed = time.perf_counter() - started

    assert len(report.jurisdictions) >= 4
    assert len(report.conflicts) >= 3
    assert elapsed < 10.0, f"Analysis took {elapsed:.2f}s (limit 10.0s)"
