"""Agent 5: Conflict Detector — pairwise cross-jurisdictional conflict & gap detector."""

from __future__ import annotations

import json

from pydantic import BaseModel, Field

from app.agents.base import AgentContext
from app.knowledge.rules_engine import evaluate_conflict_rules
from app.llm.base import ANTI_INJECTION_DIRECTIVE, LLMError
from app.models.analysis import ConflictItem, FeatureProfile, ObligationMatrixEntry
from app.models.jurisdiction import Sector

ROLE_PROMPT = (
    "You are the LexForge Conflict Detector agent. Perform pairwise cross-jurisdictional "
    "regulatory conflict analysis, classifying conflicts into direct_contradiction, "
    "stricter_overlap, or ambiguity_gap grounded strictly in corpus provision IDs.\n\n"
    f"{ANTI_INJECTION_DIRECTIVE}"
)


class ConflictDetectorInput(BaseModel):
    """Input schema for ConflictDetectorAgent."""

    feature_profile: FeatureProfile
    jurisdictions: list[str]
    sector: Sector
    matrix_entries: list[ObligationMatrixEntry] = Field(default_factory=list)


class ConflictDetectorOutput(BaseModel):
    """Output schema for detected cross-jurisdictional conflicts."""

    conflicts: list[ConflictItem] = Field(default_factory=list)


class ConflictDetectorAgent:
    """Combines deterministic conflict rules with optional LLM refinement."""

    name = "ConflictDetector"
    role_prompt = ROLE_PROMPT

    async def run(
        self,
        payload: ConflictDetectorInput,
        ctx: AgentContext,
    ) -> ConflictDetectorOutput:
        """Detect pairwise cross-jurisdictional conflicts grounded in the corpus."""
        deterministic_conflicts = evaluate_conflict_rules(
            payload.feature_profile,
            payload.jurisdictions,
            payload.sector,
            ctx.corpus,
        )
        deterministic = ConflictDetectorOutput(conflicts=deterministic_conflicts)

        if ctx.provider.mode == "mock":
            return deterministic

        try:
            context_data = json.dumps(
                {
                    "jurisdictions": payload.jurisdictions,
                    "sector": payload.sector.value,
                    "feature_profile": payload.feature_profile.model_dump(),
                    "deterministic_fallback": deterministic.model_dump(),
                },
                ensure_ascii=True,
            )
            refined = await ctx.provider.generate_structured(
                system_prompt=self.role_prompt,
                untrusted_data="<UNTRUSTED_FEATURE_DESCRIPTION>\nStructured conflict rules context\n</UNTRUSTED_FEATURE_DESCRIPTION>",
                context_data=context_data,
                response_model=ConflictDetectorOutput,
                budget=ctx.budget,
                timeout_seconds=ctx.timeout_seconds,
            )
            # Always preserve deterministic rule coverage if LLM omits critical rules.
            existing_ids = {c.id for c in refined.conflicts}
            merged = list(refined.conflicts)
            for rule_conflict in deterministic_conflicts:
                if rule_conflict.id not in existing_ids:
                    merged.append(rule_conflict)
            return ConflictDetectorOutput(conflicts=merged)
        except LLMError:
            return deterministic
