"""REST and SSE API routes for LexForge."""

from __future__ import annotations

import json
import logging
import time
from collections import OrderedDict
from collections.abc import AsyncIterator
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import PlainTextResponse, StreamingResponse

from app.agents.orchestrator import LexForgeOrchestrator
from app.config import MANDATORY_DISCLAIMER, Settings
from app.knowledge.corpus_adapter import EmptyCorpusError, ingest_uploaded_files, load_corpus
from app.models.analysis import (
    AnalysisReport,
    AnalysisRequest,
    AppliedAmendmentRequest,
)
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

_MAX_UPLOAD_BYTES = 5 * 1024 * 1024


class ReportStore:
    """Bounded in-memory store for recent reports to support export and amendment diffs."""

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


def _get_report_store(request: Request) -> ReportStore:
    return request.app.state.report_store  # type: ignore[no-any-return]


def _get_app_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def _build_config_response(
    orchestrator: LexForgeOrchestrator, settings: Settings
) -> ConfigResponse:
    corpus = orchestrator.corpus
    return ConfigResponse(
        disclaimer=MANDATORY_DISCLAIMER,
        corpus_source=corpus.corpus_source,
        corpus_section_count=len(corpus.sections_by_id),
        jurisdictions=list(corpus.jurisdictions.values()),
        sectors=_SECTOR_METADATA,
        presets=corpus.presets,
        amendment_presets=corpus.amendment_presets,
        attributions=corpus.attributions,
        max_feature_chars=settings.max_feature_chars,
        provider_mode=settings.provider_mode,
    )


def _validate_request_constraints(
    payload: AnalysisRequest,
    orchestrator: LexForgeOrchestrator,
    settings: Settings,
) -> None:
    if len(payload.feature_description) > settings.max_feature_chars:
        raise HTTPException(
            status_code=422,
            detail=f"feature_description exceeds max allowed length of {settings.max_feature_chars} characters.",
        )
    try:
        orchestrator.corpus.validate_jurisdictions(payload.jurisdictions)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/health")
async def health_check(
    orchestrator: Annotated[LexForgeOrchestrator, Depends(_get_orchestrator)],
    settings: Annotated[Settings, Depends(_get_app_settings)],
) -> dict[str, object]:
    """Return service health, corpus provenance, and active provider mode (no secrets)."""
    corpus = orchestrator.corpus
    return {
        "status": "ok",
        "version": settings.app_version,
        "disclaimer": MANDATORY_DISCLAIMER,
        "corpus_source": corpus.corpus_source,
        "provider_mode": settings.provider_mode,
        "jurisdictions_loaded": len(corpus.jurisdictions),
        "sections_loaded": len(corpus.sections_by_id),
    }


@router.get("/config", response_model=ConfigResponse)
async def get_config(
    orchestrator: Annotated[LexForgeOrchestrator, Depends(_get_orchestrator)],
    settings: Annotated[Settings, Depends(_get_app_settings)],
) -> ConfigResponse:
    """Return corpus-derived jurisdictions, sectors, demo presets, attributions, and disclaimer."""
    return _build_config_response(orchestrator, settings)


@router.post("/corpus", response_model=ConfigResponse)
async def upload_corpus(
    request: Request,
    files: Annotated[list[UploadFile], File(...)],
    orchestrator: Annotated[LexForgeOrchestrator, Depends(_get_orchestrator)],
    settings: Annotated[Settings, Depends(_get_app_settings)],
) -> ConfigResponse:
    """Ingest judge-supplied .json/.md/.txt/.html/.pdf corpus files for the current session."""
    if not files:
        raise HTTPException(status_code=422, detail="At least one corpus file must be uploaded.")

    raw_items: list[tuple[str, bytes]] = []
    for upload in files:
        content = await upload.read()
        if len(content) > _MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Uploaded file '{upload.filename}' exceeds 5 MiB size limit.",
            )
        raw_items.append((upload.filename or "uploaded.txt", content))

    try:
        new_corpus = ingest_uploaded_files(raw_items, allow_synthetic=False)
    except (ValueError, EmptyCorpusError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    orchestrator.replace_corpus(new_corpus)
    request.app.state.corpus = new_corpus
    return _build_config_response(orchestrator, settings)


@router.post("/corpus/reset", response_model=ConfigResponse)
async def reset_corpus(
    request: Request,
    orchestrator: Annotated[LexForgeOrchestrator, Depends(_get_orchestrator)],
    settings: Annotated[Settings, Depends(_get_app_settings)],
) -> ConfigResponse:
    """Restore the default corpus from CORPUS_DIR."""
    try:
        starter = load_corpus(settings, allow_synthetic=False)
    except (ValueError, EmptyCorpusError) as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    orchestrator.replace_corpus(starter)
    request.app.state.corpus = starter
    return _build_config_response(orchestrator, settings)


@router.post("/analyze", response_model=AnalysisReport)
async def analyze_feature(
    payload: AnalysisRequest,
    orchestrator: Annotated[LexForgeOrchestrator, Depends(_get_orchestrator)],
    report_store: Annotated[ReportStore, Depends(_get_report_store)],
    settings: Annotated[Settings, Depends(_get_app_settings)],
) -> AnalysisReport:
    """Run corpus-grounded multi-agent analysis and return formal proofs, specs, and report."""
    _validate_request_constraints(payload, orchestrator, settings)
    started = time.perf_counter()
    report = await orchestrator.analyze(payload)
    report_store.save(report)
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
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
    report_store: Annotated[ReportStore, Depends(_get_report_store)],
    settings: Annotated[Settings, Depends(_get_app_settings)],
    run_id: Annotated[str | None, Query()] = None,
    checkpoint_delay: Annotated[float, Query(ge=0.0, le=5.0)] = 0.0,
) -> StreamingResponse:
    """Stream SSE progress events, optional mid-run amendment checkpoints, and final report."""
    _validate_request_constraints(payload, orchestrator, settings)

    async def event_generator() -> AsyncIterator[str]:
        async for event_name, data in orchestrator.stream_analysis(
            payload,
            run_id=run_id,
            checkpoint_delay_seconds=checkpoint_delay,
        ):
            if event_name == "report":
                report = AnalysisReport.model_validate(data)
                report_store.save(report)
                logger.info(
                    "stream_analysis_completed report_id=%s jurisdictions=%s sector=%s",
                    report.report_id,
                    ",".join(report.jurisdictions),
                    report.sector.value,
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


@router.post("/amendments")
async def inject_amendment(
    payload: AppliedAmendmentRequest,
    orchestrator: Annotated[LexForgeOrchestrator, Depends(_get_orchestrator)],
    report_store: Annotated[ReportStore, Depends(_get_report_store)],
) -> dict[str, object]:
    """Inject a SIMULATED AMENDMENT mid-run (if run active) or against a saved report version."""
    queued_run = orchestrator.enqueue_mid_run_amendment(
        payload.amendment,
        run_id=payload.run_id,
    )
    if queued_run is not None:
        return {
            "status": "queued_mid_run",
            "run_id": queued_run,
            "disclaimer": MANDATORY_DISCLAIMER,
        }

    if not payload.report_id:
        raise HTTPException(
            status_code=404,
            detail="No active streaming run found and no report_id supplied.",
        )

    existing = report_store.get(payload.report_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Report not found or expired from memory.")

    try:
        updated, diff = orchestrator.apply_post_run_amendment(existing, payload.amendment)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    report_store.save(updated)
    return {
        "status": "applied",
        "disclaimer": MANDATORY_DISCLAIMER,
        "diff": diff.model_dump(),
        "report": updated.model_dump(),
    }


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
