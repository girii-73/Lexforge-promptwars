"""Deterministic zero-network MockProvider driven by corpus facts and rules."""

from __future__ import annotations

import json
import re
from typing import TypeVar

from pydantic import BaseModel

from app.knowledge.conflict_prover import extract_feature_profile_deterministic
from app.llm.base import LLMProvider, LLMValidationError, TokenBudgetTracker
from app.models.analysis import FeatureProfile
from app.models.jurisdiction import Sector

T = TypeVar("T", bound=BaseModel)

_TAG_CONTENT_RE = re.compile(
    r"<UNTRUSTED_FEATURE_DESCRIPTION>\s*(.*?)\s*</UNTRUSTED_FEATURE_DESCRIPTION>",
    re.DOTALL,
)


def _unwrap_feature(wrapped: str) -> str:
    match = _TAG_CONTENT_RE.search(wrapped)
    return match.group(1).strip() if match else wrapped.strip()


class MockProvider(LLMProvider):
    """Offline deterministic provider used by default when GEMINI_API_KEY is unset."""

    mode = "mock"

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        untrusted_data: str,
        context_data: str,
        response_model: type[T],
        budget: TokenBudgetTracker,
        timeout_seconds: float,
    ) -> T:
        """Return deterministic Pydantic output without network access."""
        _ = timeout_seconds
        estimated = budget.estimate_tokens(system_prompt + untrusted_data + context_data)
        budget.reserve(estimated)

        if response_model is FeatureProfile:
            ctx = json.loads(context_data) if context_data else {}
            sector_raw = str(ctx.get("sector", "general"))
            sector = (
                Sector(sector_raw) if sector_raw in {s.value for s in Sector} else Sector.GENERAL
            )
            feature_text = _unwrap_feature(untrusted_data)
            profile = extract_feature_profile_deterministic(feature_text, sector)
            return response_model.model_validate(profile.model_dump())

        if context_data:
            try:
                payload = json.loads(context_data)
                if isinstance(payload, dict) and "deterministic_fallback" in payload:
                    return response_model.model_validate(payload["deterministic_fallback"])
            except Exception as exc:  # pragma: no cover - defensive guard
                raise LLMValidationError(
                    f"MockProvider failed to parse context fallback: {exc}"
                ) from exc

        raise LLMValidationError(
            f"MockProvider does not have a deterministic template for {response_model.__name__}."
        )
