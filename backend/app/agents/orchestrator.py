"""Agent 1: Orchestrator — coordinates all agents with timeouts, parallelism, and SSE."""

from __future__ import annotations

import asyncio
import time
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
from app.agents.report_composer import ReportComposerAgent, ReportComposerInput
from app.agents.resolution_strategist import (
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
from app.knowledge.loader import KnowledgeCorpus
from app.knowledge.retrieval import BM25Retriever
from app.llm.base import LLMProvider, TokenBudgetTracker
from app.llm.cache import AnalysisLRUCache, compute_cache_key
from app.models.analysis import (
    AgentTraceEvent,
    AnalysisReport,
    AnalysisRequest,
    ObligationMatrixEntry,
)
from app.models.jurisdiction import JurisdictionConfig


class LexForgeOrchestrator:
    """Custom lightweight async orchestrator executing LexForge's 8-agent pipeline."""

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
        self._retriever = BM25Retriever(corpus.list_provisions())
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
            message=f"Analyzing {j_cfg.name} provisions...",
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
                message=f"Mapped {len(res.matrix_entries)} obligation(s) in {j_cfg.code}.",
            )
            return res
        except TimeoutError:
            elapsed = (time.perf_counter() - started) * 1000.0
            await ctx.emit_trace(
                step=step_index,
                agent_name=agent_label,
                status="degraded",
                duration_ms=elapsed,
                message=f"Timed out analyzing {j_cfg.code}; continuing with remaining jurisdictions.",
            )
            return JurisdictionAnalysisOutput(
                jurisdiction=j_cfg.code,
                matrix_entries=[],
                retrieved_provision_ids=[],
                notes=f"Timed out after {ctx.timeout_seconds}s.",
            )
        except Exception as exc:  # pragma: no cover - defensive boundary
            elapsed = (time.perf_counter() - started) * 1000.0
            await ctx.emit_trace(
                step=step_index,
                agent_name=agent_label,
                status="failed",
                duration_ms=elapsed,
                message=f"Jurisdiction analyst error in {j_cfg.code}: {type(exc).__name__}.",
            )
            return JurisdictionAnalysisOutput(
                jurisdiction=j_cfg.code,
                matrix_entries=[],
                retrieved_provision_ids=[],
                notes=f"Error: {type(exc).__name__}",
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
            message=f"Evaluating {req.sector.value} sector overlays...",
        )
        try:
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
                message=f"Found {len(res.overlay_provision_ids)} {req.sector.value} overlay provision(s).",
            )
            return res
        except TimeoutError:
            elapsed = (time.perf_counter() - started) * 1000.0
            await ctx.emit_trace(
                step=step_index,
                agent_name="SectorSpecialist",
                status="degraded",
                duration_ms=elapsed,
                message="Sector specialist timed out; continuing with core jurisdictional matrix.",
            )
            return SectorOverlayOutput(sector=req.sector)

    async def analyze(
        self,
        request: AnalysisRequest,
        *,
        trace_sink: TraceSink | None = None,
    ) -> AnalysisReport:
        """Execute the full multi-agent regulatory analysis pipeline."""
        validated_codes = self._corpus.validate_jurisdictions(request.jurisdictions)
        cache_key = compute_cache_key(
            request.feature_description,
            validated_codes,
            request.sector,
            self._provider.mode,
        )
        cached = self._cache.get(cache_key)
        if cached is not None:
            if trace_sink is not None:
                for event in cached.agent_trace:
                    await trace_sink(event)
            return cached

        trace_log: list[AgentTraceEvent] = []

        async def collect_and_forward(event: AgentTraceEvent) -> None:
            trace_log.append(event)
            if trace_sink is not None:
                await trace_sink(event)

        ctx = AgentContext(
            corpus=self._corpus,
            retriever=self._retriever,
            provider=self._provider,
            budget=TokenBudgetTracker(self._settings.llm_token_budget),
            timeout_seconds=self._settings.agent_timeout_seconds,
            trace_sink=collect_and_forward,
        )

        # Step 1: Orchestrator planning
        await ctx.emit_trace(
            step=1,
            agent_name="Orchestrator",
            status="completed",
            duration_ms=1.0,
            message=f"Planned {len(validated_codes)} parallel jurisdiction analysts + {request.sector.value} sector specialist.",
        )

        # Step 2: Feature Profiler
        t_prof = time.perf_counter()
        await ctx.emit_trace(
            step=2,
            agent_name="FeatureProfiler",
            status="started",
            duration_ms=0.0,
            message="Extracting structured FeatureProfile from delimited input...",
        )
        profile, prof_degraded = await asyncio.wait_for(
            self._profiler.run(
                FeatureProfilerInput(
                    feature_description=request.feature_description,
                    sector=request.sector,
                ),
                ctx,
            ),
            timeout=ctx.timeout_seconds + 1.0,
        )
        await ctx.emit_trace(
            step=2,
            agent_name="FeatureProfiler",
            status="degraded" if prof_degraded else "completed",
            duration_ms=(time.perf_counter() - t_prof) * 1000.0,
            message=(
                "Extracted FeatureProfile via deterministic fallback."
                if prof_degraded
                else f"Identified {len(profile.data_categories)} data categories & {len(profile.ai_capabilities)} AI capabilities."
            ),
        )

        # Step 3: Parallel Jurisdiction Analysts + Sector Specialist via asyncio.gather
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
        jurisdiction_outputs: list[JurisdictionAnalysisOutput] = list(parallel_results[:-1])  # type: ignore[arg-type]
        sector_output: SectorOverlayOutput = parallel_results[-1]  # type: ignore[assignment]

        merged_matrix: list[ObligationMatrixEntry] = []
        for out in jurisdiction_outputs:
            merged_matrix.extend(out.matrix_entries)
        merged_matrix.extend(sector_output.additional_matrix_entries)

        # Step 4: Conflict Detector
        conflict_step = sector_step + 1
        t_conf = time.perf_counter()
        await ctx.emit_trace(
            step=conflict_step,
            agent_name="ConflictDetector",
            status="started",
            duration_ms=0.0,
            message="Running pairwise cross-jurisdictional conflict detection...",
        )
        conflict_out = await asyncio.wait_for(
            self._conflict_detector.run(
                ConflictDetectorInput(
                    feature_profile=profile,
                    jurisdictions=validated_codes,
                    sector=request.sector,
                    matrix_entries=merged_matrix,
                ),
                ctx,
            ),
            timeout=ctx.timeout_seconds,
        )
        await ctx.emit_trace(
            step=conflict_step,
            agent_name="ConflictDetector",
            status="completed",
            duration_ms=(time.perf_counter() - t_conf) * 1000.0,
            message=f"Detected {len(conflict_out.conflicts)} cross-jurisdictional conflict(s).",
        )

        # Step 5: Resolution Strategist
        res_step = conflict_step + 1
        t_res = time.perf_counter()
        await ctx.emit_trace(
            step=res_step,
            agent_name="ResolutionStrategist",
            status="started",
            duration_ms=0.0,
            message="Ranking engineering and contractual resolution strategies...",
        )
        resolution_out = await asyncio.wait_for(
            self._resolution_strategist.run(
                ResolutionStrategistInput(
                    feature_profile=profile,
                    conflicts=conflict_out.conflicts,
                    jurisdictions=validated_codes,
                    sector=request.sector,
                ),
                ctx,
            ),
            timeout=ctx.timeout_seconds,
        )
        await ctx.emit_trace(
            step=res_step,
            agent_name="ResolutionStrategist",
            status="completed",
            duration_ms=(time.perf_counter() - t_res) * 1000.0,
            message=f"Ranked {len(resolution_out.strategies)} resolution strategies.",
        )

        # Step 6: Verifier/Critic
        ver_step = res_step + 1
        t_ver = time.perf_counter()
        await ctx.emit_trace(
            step=ver_step,
            agent_name="VerifierCritic",
            status="started",
            duration_ms=0.0,
            message="Auditing citations and verification status against corpus...",
        )
        verifier_out = await self._verifier.run(
            VerifierCriticInput(
                matrix=merged_matrix,
                conflicts=conflict_out.conflicts,
            ),
            ctx,
        )
        await ctx.emit_trace(
            step=ver_step,
            agent_name="VerifierCritic",
            status="completed",
            duration_ms=(time.perf_counter() - t_ver) * 1000.0,
            message=(
                f"Verified {len(verifier_out.verified_conflicts)} conflict(s); "
                f"rejected {verifier_out.rejected_claims_count}; "
                f"{verifier_out.unverified_count} unverified citation(s) flagged for review."
            ),
        )

        # Step 7: Report Composer
        comp_step = ver_step + 1
        t_comp = time.perf_counter()
        await ctx.emit_trace(
            step=comp_step,
            agent_name="ReportComposer",
            status="completed",
            duration_ms=1.0,
            message="Compiled explainable risk breakdown and JSON/Markdown report.",
        )

        report = await self._composer.run(
            ReportComposerInput(
                provider_used=self._provider.mode,
                feature_profile=profile,
                jurisdictions=validated_codes,
                sector=request.sector,
                matrix=verifier_out.verified_matrix,
                conflicts=verifier_out.verified_conflicts,
                resolutions=resolution_out.strategies,
                agent_trace=list(trace_log),
                unverified_count=verifier_out.unverified_count,
                human_review_required=verifier_out.human_review_required,
            ),
            ctx,
        )
        _ = t_comp
        self._cache.put(cache_key, report)
        return report

    async def stream_analysis(
        self,
        request: AnalysisRequest,
    ) -> AsyncIterator[tuple[str, dict[str, Any]]]:
        """Yield SSE (event_name, payload) tuples as agents progress through analysis."""
        queue: asyncio.Queue[tuple[str, dict[str, Any]] | None] = asyncio.Queue()

        async def sink(event: AgentTraceEvent) -> None:
            await queue.put(("trace", event.model_dump()))

        async def worker() -> None:
            try:
                report = await self.analyze(request, trace_sink=sink)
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
