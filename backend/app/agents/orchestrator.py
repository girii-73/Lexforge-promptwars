"""Agent 1: Orchestrator — coordinates agents, checkpoints, and mid-run simulated amendments."""

from __future__ import annotations

import asyncio
import hashlib
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

from app.agents.base import AgentContext, TraceSink
from app.agents.conflict_detector import ConflictDetectorAgent, ConflictDetectorInput
from app.agents.feature_profiler import FeatureProfilerAgent, FeatureProfilerInput
from app.agents.jurisdiction_analyst import (
    JurisdictionAnalysisOutput,
    JurisdictionAnalystAgent,
    JurisdictionAnalystInput,
)
from app.agents.report_composer import (
    ReportComposerAgent,
    ReportComposerInput,
    render_markdown_report,
)
from app.agents.resolution_strategist import (
    ResolutionPlanOutput,
    ResolutionStrategistAgent,
    ResolutionStrategistInput,
)
from app.agents.sector_specialist import (
    SectorOverlayOutput,
    SectorSpecialistAgent,
    SectorSpecialistInput,
)
from app.agents.verifier_critic import VerifierCriticAgent, VerifierCriticInput
from app.config import Settings
from app.knowledge.amendment_engine import apply_amendment_and_diff
from app.knowledge.conflict_prover import OntologyRule, load_ontology
from app.knowledge.corpus_adapter import KnowledgeCorpus
from app.knowledge.retrieval import BM25Retriever, TaxonomyDefinition, load_taxonomy
from app.llm.base import LLMProvider, TokenBudgetTracker
from app.llm.cache import AnalysisLRUCache, compute_cache_key
from app.models.analysis import (
    AgentTraceEvent,
    AmendmentInput,
    AnalysisReport,
    AnalysisRequest,
    ObligationMatrixEntry,
    SpecDiff,
)
from app.models.jurisdiction import JurisdictionConfig
from app.models.regulation import CorpusSection


class LexForgeOrchestrator:
    """Custom async orchestrator with checkpointed mid-run amendment re-evaluation."""

    name = "Orchestrator"

    def __init__(
        self,
        *,
        corpus: KnowledgeCorpus,
        provider: LLMProvider,
        settings: Settings,
        cache: AnalysisLRUCache,
    ) -> None:
        self._corpus = corpus
        self._taxonomy: TaxonomyDefinition = load_taxonomy(settings.taxonomy_path)
        self._ontology: list[OntologyRule] = load_ontology(settings.ontology_path)
        self._retriever = BM25Retriever(corpus.list_sections(), self._taxonomy)
        self._provider = provider
        self._settings = settings
        self._cache = cache

        self._profiler = FeatureProfilerAgent()
        self._analyst = JurisdictionAnalystAgent()
        self._sector_specialist = SectorSpecialistAgent()
        self._conflict_detector = ConflictDetectorAgent()
        self._resolution_strategist = ResolutionStrategistAgent()
        self._verifier = VerifierCriticAgent()
        self._composer = ReportComposerAgent()

        # Active mid-run amendment queues keyed by run_id (plus most recent active run_id)
        self._run_queues: dict[str, asyncio.Queue[AmendmentInput]] = {}
        self._latest_active_run_id: str | None = None

    @property
    def corpus(self) -> KnowledgeCorpus:
        return self._corpus

    @property
    def taxonomy(self) -> TaxonomyDefinition:
        return self._taxonomy

    @property
    def ontology(self) -> list[OntologyRule]:
        return self._ontology

    def replace_corpus(self, new_corpus: KnowledgeCorpus) -> None:
        """Hot-swap the active session corpus (e.g., via POST /api/corpus) and reset cache."""
        self._corpus = new_corpus
        self._retriever = BM25Retriever(new_corpus.list_sections(), self._taxonomy)
        self._cache.clear()

    def _corpus_fingerprint(self) -> str:
        ids = sorted(self._corpus.sections_by_id.keys())
        joined = "|".join(ids)
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]

    def enqueue_mid_run_amendment(
        self,
        amendment: AmendmentInput,
        *,
        run_id: str | None = None,
    ) -> str | None:
        """Queue a simulated amendment for an active streaming run checkpoint."""
        target_id = run_id or self._latest_active_run_id
        if target_id and target_id in self._run_queues:
            self._run_queues[target_id].put_nowait(amendment)
            return target_id
        return None

    async def _run_single_jurisdiction(
        self,
        j_cfg: JurisdictionConfig,
        req: AnalysisRequest,
        profile: Any,
        ctx: AgentContext,
        step_index: int,
    ) -> JurisdictionAnalysisOutput:
        started = time.perf_counter()
        agent_label = f"JurisdictionAnalyst[{j_cfg.code}]"
        await ctx.emit_trace(
            step=step_index,
            agent_name=agent_label,
            status="started",
            duration_ms=0.0,
            message=f"Retrieving and mapping {j_cfg.name} provisions...",
        )
        try:
            res = await asyncio.wait_for(
                self._analyst.run(
                    JurisdictionAnalystInput(
                        jurisdiction=j_cfg,
                        feature_profile=profile,
                        sector=req.sector,
                    ),
                    ctx,
                ),
                timeout=ctx.timeout_seconds,
            )
            elapsed = (time.perf_counter() - started) * 1000.0
            await ctx.emit_trace(
                step=step_index,
                agent_name=agent_label,
                status="completed",
                duration_ms=elapsed,
                message=(
                    res.empty_notice
                    if res.empty_notice
                    else f"Retrieved {len(res.matrix_entries)} section(s) in {j_cfg.code}."
                ),
            )
            return res
        except TimeoutError:
            elapsed = (time.perf_counter() - started) * 1000.0
            await ctx.emit_trace(
                step=step_index,
                agent_name=agent_label,
                status="degraded",
                duration_ms=elapsed,
                message=f"Timed out analyzing {j_cfg.code}; continuing cleanly.",
            )
            return JurisdictionAnalysisOutput(
                jurisdiction=j_cfg.code,
                notes=f"Timed out after {ctx.timeout_seconds}s.",
            )

    async def _run_sector_specialist(
        self,
        req: AnalysisRequest,
        profile: Any,
        ctx: AgentContext,
        step_index: int,
    ) -> SectorOverlayOutput:
        started = time.perf_counter()
        await ctx.emit_trace(
            step=step_index,
            agent_name="SectorSpecialist",
            status="started",
            duration_ms=0.0,
            message=f"Mapping {req.sector.value} taxonomy overlays...",
        )
        res = await asyncio.wait_for(
            self._sector_specialist.run(
                SectorSpecialistInput(
                    sector=req.sector,
                    feature_profile=profile,
                    jurisdictions=req.jurisdictions,
                ),
                ctx,
            ),
            timeout=ctx.timeout_seconds,
        )
        elapsed = (time.perf_counter() - started) * 1000.0
        await ctx.emit_trace(
            step=step_index,
            agent_name="SectorSpecialist",
            status="completed",
            duration_ms=elapsed,
            message=f"Retrieved {len(res.overlay_section_ids)} {req.sector.value} overlay section(s).",
        )
        return res

    async def analyze(
        self,
        request: AnalysisRequest,
        *,
        trace_sink: TraceSink | None = None,
        sse_sink: Any = None,
        run_id: str | None = None,
        checkpoint_delay_seconds: float = 0.0,
    ) -> AnalysisReport:
        """Execute full corpus-grounded pipeline with mid-run amendment checkpoint support."""
        validated_codes = self._corpus.validate_jurisdictions(request.jurisdictions)
        active_run_id = run_id or f"RUN-{uuid.uuid4().hex[:8].upper()}"

        # Use cache when no live streaming checkpoint queue is active
        cache_key = compute_cache_key(
            request.feature_description,
            validated_codes,
            request.sector,
            self._provider.mode,
            self._corpus_fingerprint(),
        )
        if sse_sink is None:
            cached = self._cache.get(cache_key)
            if cached is not None:
                if trace_sink is not None:
                    for ev in cached.agent_trace:
                        await trace_sink(ev)
                return cached

        amendment_queue: asyncio.Queue[AmendmentInput] = asyncio.Queue()
        self._run_queues[active_run_id] = amendment_queue
        self._latest_active_run_id = active_run_id

        trace_log: list[AgentTraceEvent] = []

        async def collect_and_forward(event: AgentTraceEvent) -> None:
            trace_log.append(event)
            if trace_sink is not None:
                await trace_sink(event)

        ctx = AgentContext(
            corpus=self._corpus,
            retriever=self._retriever,
            taxonomy=self._taxonomy,
            ontology=self._ontology,
            provider=self._provider,
            budget=TokenBudgetTracker(self._settings.llm_token_budget),
            timeout_seconds=self._settings.agent_timeout_seconds,
            trace_sink=collect_and_forward,
        )

        try:
            await ctx.emit_trace(
                step=1,
                agent_name="Orchestrator",
                status="completed",
                duration_ms=1.0,
                message=f"Initialized run {active_run_id} across {', '.join(validated_codes)}.",
            )

            # Step 2: Feature Profiler
            t_prof = time.perf_counter()
            profile, prof_degraded = await self._profiler.run(
                FeatureProfilerInput(
                    feature_description=request.feature_description,
                    sector=request.sector,
                ),
                ctx,
            )
            await ctx.emit_trace(
                step=2,
                agent_name="FeatureProfiler",
                status="degraded" if prof_degraded else "completed",
                duration_ms=(time.perf_counter() - t_prof) * 1000.0,
                message=f"Extracted {len(profile.feature_facts)} technical feature facts.",
            )

            # Step 3: Parallel Jurisdiction Analysts + Sector Specialist
            analyst_tasks = [
                self._run_single_jurisdiction(
                    self._corpus.jurisdictions[code],
                    request,
                    profile,
                    ctx,
                    3 + idx,
                )
                for idx, code in enumerate(validated_codes)
            ]
            sector_step = 3 + len(validated_codes)
            parallel_results = await asyncio.gather(
                *analyst_tasks,
                self._run_sector_specialist(request, profile, ctx, sector_step),
            )
            j_outputs: list[JurisdictionAnalysisOutput] = list(parallel_results[:-1])  # type: ignore[arg-type]
            s_output: SectorOverlayOutput = parallel_results[-1]  # type: ignore[assignment]

            merged_matrix: list[ObligationMatrixEntry] = []
            seen_sections: dict[str, CorpusSection] = {}
            empty_notices: dict[str, str] = {}
            agent_claim_audits = []
            for j_out in j_outputs:
                merged_matrix.extend(j_out.matrix_entries)
                agent_claim_audits.extend(j_out.audit_entries)
                if j_out.empty_notice:
                    empty_notices[j_out.jurisdiction] = j_out.empty_notice
                for ret in j_out.retrieved_sections:
                    seen_sections[ret.section.section_id] = ret.section

            merged_matrix.extend(s_output.additional_matrix_entries)
            for sid in s_output.overlay_section_ids:
                sec = self._corpus.get_section(sid)
                if sec is not None:
                    seen_sections[sid] = sec

            # Step 4: Formal Conflict Prover
            conflict_step = sector_step + 1
            t_conf = time.perf_counter()
            conflict_out = await self._conflict_detector.run(
                ConflictDetectorInput(
                    feature_profile=profile,
                    jurisdictions=validated_codes,
                    sector=request.sector,
                    retrieved_sections=list(seen_sections.values()),
                ),
                ctx,
            )
            await ctx.emit_trace(
                step=conflict_step,
                agent_name="ConflictDetector",
                status="completed",
                duration_ms=(time.perf_counter() - t_conf) * 1000.0,
                message=(
                    f"Normalized {len(conflict_out.normalized_clauses)} clauses; "
                    f"proved {len(conflict_out.conflicts)} formal conflict(s)."
                ),
            )

            # Step 5: Resolution Strategist + Architecture & Policy Spec v1
            res_step = conflict_step + 1
            t_res = time.perf_counter()
            res_out: ResolutionPlanOutput = await self._resolution_strategist.run(
                ResolutionStrategistInput(
                    feature_profile=profile,
                    conflicts=conflict_out.conflicts,
                    clauses=conflict_out.normalized_clauses,
                    jurisdictions=validated_codes,
                    sector=request.sector,
                ),
                ctx,
            )
            await ctx.emit_trace(
                step=res_step,
                agent_name="ResolutionStrategist",
                status="completed",
                duration_ms=(time.perf_counter() - t_res) * 1000.0,
                message=(
                    f"Drafted Architecture Spec v1 and {len(res_out.policy_requirements)} policy requirement(s)."
                ),
            )

            # Step 6: Deterministic Citation Verifier & Rights Guard (NO LLM)
            ver_step = res_step + 1
            t_ver = time.perf_counter()
            ver_out = await self._verifier.run(
                VerifierCriticInput(
                    matrix=merged_matrix,
                    conflicts=conflict_out.conflicts,
                    workarounds=res_out.workarounds,
                    requirements=res_out.policy_requirements,
                    clauses=conflict_out.normalized_clauses,
                ),
                ctx,
            )
            await ctx.emit_trace(
                step=ver_step,
                agent_name="VerifierCritic",
                status="completed",
                duration_ms=(time.perf_counter() - t_ver) * 1000.0,
                message=(
                    f"Citation Verifier & Rights Guard passed {len(ver_out.verified_conflicts)} conflict(s); "
                    f"dropped {ver_out.dropped_count} ungrounded item(s)."
                ),
            )

            # Step 7: Report Composer (Spec v1)
            comp_step = ver_step + 1
            await ctx.emit_trace(
                step=comp_step,
                agent_name="ReportComposer",
                status="completed",
                duration_ms=1.0,
                message="Compiled Spec v1 with formal proofs and compliance-engineering disclaimer.",
            )

            report = await self._composer.run(
                ReportComposerInput(
                    run_id=active_run_id,
                    provider_used=self._provider.mode,
                    feature_profile=profile,
                    jurisdictions=validated_codes,
                    sector=request.sector,
                    retrieval_log=ctx.retrieval_log,
                    normalized_clauses=conflict_out.normalized_clauses,
                    matrix=ver_out.verified_matrix,
                    clause_matrix=conflict_out.clause_matrix,
                    conflicts=ver_out.verified_conflicts,
                    workarounds=ver_out.verified_workarounds,
                    architecture_spec=res_out.architecture_spec,
                    policy_requirements=ver_out.verified_requirements,
                    citation_audit=[*agent_claim_audits, *ver_out.citation_audit],
                    rights_guard_audit=ver_out.rights_guard_audit,
                    ungrounded_dropped_count=ver_out.dropped_count,
                    empty_jurisdictions_notices=empty_notices,
                    agent_trace=list(trace_log),
                ),
                ctx,
            )

            # Mid-run amendment checkpoint window (allows live POST /api/amendments during SSE run)
            if checkpoint_delay_seconds > 0 and amendment_queue.empty():
                await asyncio.sleep(checkpoint_delay_seconds)

            while not amendment_queue.empty():
                amendment = amendment_queue.get_nowait()
                if sse_sink is not None:
                    await sse_sink(("amendment_received", amendment.model_dump()))
                await ctx.emit_trace(
                    step=len(trace_log) + 1,
                    agent_name="AmendmentEngine",
                    status="started",
                    duration_ms=0.0,
                    message=f"[SIMULATED AMENDMENT] Received {amendment.operation.value} on {amendment.target_section_id}.",
                )
                t_amd = time.perf_counter()
                updated_report, diff = apply_amendment_and_diff(
                    report=report,
                    base_corpus=self._corpus,
                    amendment=amendment,
                    taxonomy=self._taxonomy,
                    ontology=self._ontology,
                )
                if sse_sink is not None:
                    await sse_sink(
                        (
                            "impact_analysis",
                            {
                                "impacted_section_ids": diff.impacted_section_ids,
                                "impacted_item_ids": diff.impacted_item_ids,
                                "unaffected_item_ids": diff.unaffected_item_ids,
                            },
                        )
                    )
                    await sse_sink(
                        (
                            "re_evaluating",
                            {
                                "target_section_id": amendment.target_section_id,
                                "to_version": diff.to_version,
                            },
                        )
                    )
                    await sse_sink(("spec_diff", diff.model_dump()))
                await ctx.emit_trace(
                    step=len(trace_log) + 1,
                    agent_name="AmendmentEngine",
                    status="completed",
                    duration_ms=(time.perf_counter() - t_amd) * 1000.0,
                    message=diff.summary,
                )
                report = updated_report.model_copy(update={"agent_trace": list(trace_log)})
                report = report.model_copy(
                    update={"markdown_export": render_markdown_report(report)}
                )

            if sse_sink is None:
                self._cache.put(cache_key, report)
            return report
        finally:
            self._run_queues.pop(active_run_id, None)
            if self._latest_active_run_id == active_run_id:
                self._latest_active_run_id = None

    def apply_post_run_amendment(
        self,
        report: AnalysisReport,
        amendment: AmendmentInput,
    ) -> tuple[AnalysisReport, SpecDiff]:
        """Apply a simulated amendment against an existing report version and compute diff."""
        updated, diff = apply_amendment_and_diff(
            report=report,
            base_corpus=self._corpus,
            amendment=amendment,
            taxonomy=self._taxonomy,
            ontology=self._ontology,
        )
        updated = updated.model_copy(update={"markdown_export": render_markdown_report(updated)})
        return updated, diff

    async def stream_analysis(
        self,
        request: AnalysisRequest,
        *,
        run_id: str | None = None,
        checkpoint_delay_seconds: float = 0.0,
    ) -> AsyncIterator[tuple[str, dict[str, Any]]]:
        """Yield SSE events (run_started, trace, amendment_received, impact_analysis, re_evaluating, spec_diff, report)."""
        queue: asyncio.Queue[tuple[str, dict[str, Any]] | None] = asyncio.Queue()
        active_run_id = run_id or f"RUN-{uuid.uuid4().hex[:8].upper()}"

        async def trace_sink(event: AgentTraceEvent) -> None:
            await queue.put(("trace", event.model_dump()))

        async def sse_sink(item: tuple[str, dict[str, Any]]) -> None:
            await queue.put(item)

        async def worker() -> None:
            try:
                await queue.put(("run_started", {"run_id": active_run_id}))
                report = await self.analyze(
                    request,
                    trace_sink=trace_sink,
                    sse_sink=sse_sink,
                    run_id=active_run_id,
                    checkpoint_delay_seconds=checkpoint_delay_seconds,
                )
                await queue.put(("report", report.model_dump()))
            except ValueError as exc:
                await queue.put(("error", {"detail": str(exc)}))
            except Exception as exc:  # pragma: no cover - defensive boundary
                await queue.put(("error", {"detail": f"Analysis failed: {type(exc).__name__}"}))
            finally:
                await queue.put(None)

        task = asyncio.create_task(worker())
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                yield item
        finally:
            await task
