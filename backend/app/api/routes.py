"""REST and SSE API routes for LexForge."""

from __future__ import annotations

import json
import logging
import time
from collections import OrderedDict
from collections.abc import AsyncIterator
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import PlainTextResponse, StreamingResponse

from app.agents.orchestrator import LexForgeOrchestrator
from app.config import Settings
from app.knowledge.loader import KnowledgeCorpus
from app.models.analysis import AnalysisReport, AnalysisRequest
from app.models.jurisdiction import ConfigResponse, Sector

logger = logging.getLogger("lexforge.api")

router = APIRouter(prefix="/api", tags=["lexforge"])

_SECTOR_METADATA: list[dict[str, str]] = [
    {"value": Sector.AI.value, "label": "Artificial Intelligence & Automation"},
    {"value": Sector.FINTECH.value, "label": "FinTech & Payments"},
    {"value": Sector.HEALTH.value, "label": "Health & Wellness"},
    {"value": Sector.EDTECH.value, "label": "EdTech & Education"},
    {"value": Sector.TELECOM.value, "label": "Telecom & Voice Communications"},
    {"value": Sector.GENERAL.value, "label": "General Consumer SaaS"},
]


class ReportStore:
    """Bounded in-memory store for recent reports to support export downloads."""

    def __init__(self, max_items: int = 64) -> None:
        self._max_items = max_items
        self._items: OrderedDict[str, AnalysisReport] = OrderedDict()
        self._lock = Lock()

    def save(self, report: AnalysisReport) -> None:
        """Persist report in memory up to max_items."""
        with self._lock:
            self._items[report.report_id] = report
            self._items.move_to_end(report.report_id)
            while len(self._items) > self._max_items:
                self._items.popitem(last=False)

    def get(self, report_id: str) -> AnalysisReport | None:
        """Look up a report by ID."""
        with self._lock:
            return self._items.get(report_id)


def _get_orchestrator(request: Request) -> LexForgeOrchestrator:
    return request.app.state.orchestrator  # type: ignore[no-any-return]


def _get_corpus(request: Request) -> KnowledgeCorpus:
    return request.app.state.corpus  # type: ignore[no-any-return]


def _get_report_store(request: Request) -> ReportStore:
    return request.app.state.report_store  # type: ignore[no-any-return]


def _get_app_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def _validate_request_constraints(
    payload: AnalysisRequest,
    corpus: KnowledgeCorpus,
    settings: Settings,
) -> None:
    if len(payload.feature_description) > settings.max_feature_chars:
        raise HTTPException(
            status_code=422,
            detail=f"feature_description exceeds max allowed length of {settings.max_feature_chars} characters.",
        )
    try:
        corpus.validate_jurisdictions(payload.jurisdictions)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/health")
async def health_check(
    corpus: Annotated[KnowledgeCorpus, Depends(_get_corpus)],
    settings: Annotated[Settings, Depends(_get_app_settings)],
) -> dict[str, object]:
    """Return service health, corpus counts, and active provider mode (no secrets)."""
    return {
        "status": "ok",
        "version": settings.app_version,
        "provider_mode": settings.provider_mode,
        "jurisdictions_loaded": len(corpus.jurisdictions),
        "provisions_loaded": len(corpus.provisions_by_id),
    }


@router.get("/config", response_model=ConfigResponse)
async def get_config(
    corpus: Annotated[KnowledgeCorpus, Depends(_get_corpus)],
    settings: Annotated[Settings, Depends(_get_app_settings)],
) -> ConfigResponse:
    """Return supported jurisdictions, sectors, presets, and limits."""
    return ConfigResponse(
        jurisdictions=list(corpus.jurisdictions.values()),
        sectors=_SECTOR_METADATA,
        presets=corpus.presets,
        max_feature_chars=settings.max_feature_chars,
        provider_mode=settings.provider_mode,
    )


@router.post("/analyze", response_model=AnalysisReport)
async def analyze_feature(
    payload: AnalysisRequest,
    orchestrator: Annotated[LexForgeOrchestrator, Depends(_get_orchestrator)],
    corpus: Annotated[KnowledgeCorpus, Depends(_get_corpus)],
    report_store: Annotated[ReportStore, Depends(_get_report_store)],
    settings: Annotated[Settings, Depends(_get_app_settings)],
) -> AnalysisReport:
    """Run multi-agent regulatory analysis synchronously and return a full report."""
    _validate_request_constraints(payload, corpus, settings)
    started = time.perf_counter()
    report = await orchestrator.analyze(payload)
    report_store.save(report)
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
    # Never log user input prose by default.
    logger.info(
        "analysis_completed report_id=%s jurisdictions=%s sector=%s cache_hit=%s duration_ms=%.2f",
        report.report_id,
        ",".join(report.jurisdictions),
        report.sector.value,
        report.cache_hit,
        elapsed_ms,
    )
    return report


@router.post("/analyze/stream")
async def stream_analyze_feature(
    payload: AnalysisRequest,
    orchestrator: Annotated[LexForgeOrchestrator, Depends(_get_orchestrator)],
    corpus: Annotated[KnowledgeCorpus, Depends(_get_corpus)],
    report_store: Annotated[ReportStore, Depends(_get_report_store)],
    settings: Annotated[Settings, Depends(_get_app_settings)],
) -> StreamingResponse:
    """Stream agent progress events and final report over Server-Sent Events (SSE)."""
    _validate_request_constraints(payload, corpus, settings)

    async def event_generator() -> AsyncIterator[str]:
        async for event_name, data in orchestrator.stream_analysis(payload):
            if event_name == "report":
                report = AnalysisReport.model_validate(data)
                report_store.save(report)
                logger.info(
                    "stream_analysis_completed report_id=%s jurisdictions=%s sector=%s cache_hit=%s",
                    report.report_id,
                    ",".join(report.jurisdictions),
                    report.sector.value,
                    report.cache_hit,
                )
            serialized = json.dumps(data, ensure_ascii=True)
            yield f"event: {event_name}\ndata: {serialized}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/reports/{report_id}/export")
async def export_report(
    report_id: str,
    report_store: Annotated[ReportStore, Depends(_get_report_store)],
    export_format: Annotated[str, Query(alias="format", pattern="^(json|markdown)$")] = "json",
) -> Response:
    """Export a generated AnalysisReport as downloadable JSON or Markdown."""
    report = report_store.get(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found or expired from memory.")

    if export_format == "markdown":
        return PlainTextResponse(
            content=report.markdown_export,
            media_type="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{report.report_id}.md"',
            },
        )

    return Response(
        content=report.model_dump_json(indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{report.report_id}.json"',
        },
    )
