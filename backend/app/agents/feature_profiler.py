"""Agent 2: Feature Profiler — transforms untrusted prose into technical FeatureProfile facts."""

from __future__ import annotations

import json

from pydantic import BaseModel

from app.agents.base import AgentContext
from app.knowledge.conflict_prover import extract_feature_profile_deterministic
from app.llm.base import ANTI_INJECTION_DIRECTIVE, LLMError, wrap_untrusted_feature
from app.models.analysis import FeatureProfile
from app.models.jurisdiction import Sector

ROLE_PROMPT = (
    "You are the LexForge Feature Profiler agent. Extract technical data categories, "
    "data flows, minimum user age, cross-border transfer destinations, AI capabilities, "
    "and retention durations from the product feature description. Do NOT assert legal rules.\n\n"
    f"{ANTI_INJECTION_DIRECTIVE}"
)


class FeatureProfilerInput(BaseModel):
    """Input schema for FeatureProfilerAgent."""

    feature_description: str
    sector: Sector


class FeatureProfilerAgent:
    """Extracts a validated FeatureProfile from untrusted product prose."""

    name = "FeatureProfiler"
    role_prompt = ROLE_PROMPT

    async def run(
        self,
        payload: FeatureProfilerInput,
        ctx: AgentContext,
    ) -> tuple[FeatureProfile, bool]:
        """Return (FeatureProfile, degraded_to_deterministic)."""
        wrapped_input = wrap_untrusted_feature(payload.feature_description)
        context_data = json.dumps({"sector": payload.sector.value}, ensure_ascii=True)
        try:
            profile = await ctx.provider.generate_structured(
                system_prompt=self.role_prompt,
                untrusted_data=wrapped_input,
                context_data=context_data,
                response_model=FeatureProfile,
                budget=ctx.budget,
                timeout_seconds=ctx.timeout_seconds,
            )
            return profile, False
        except LLMError:
            fallback = extract_feature_profile_deterministic(
                payload.feature_description,
                payload.sector,
            )
            return fallback, True
