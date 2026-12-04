"""Regulation corpus provision schema."""

from __future__ import annotations

from pydantic import BaseModel, Field


class RegulationProvision(BaseModel):
    """Single statutory or regulatory provision stored in backend/data/regulations/*.json."""

    id: str = Field(..., min_length=3, max_length=80)
    jurisdiction: str = Field(..., min_length=2, max_length=12)
    instrument: str = Field(..., min_length=3, max_length=200)
    article_section: str = Field(..., min_length=2, max_length=120)
    topic_tags: list[str] = Field(..., min_length=1)
    paraphrased_obligation: str = Field(..., min_length=10, max_length=1500)
    applicability_conditions: list[str] = Field(..., min_length=1)
    source_url: str = Field(..., pattern=r"^https?://.+")
    last_verified: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    verified: bool
    sector_overlays: list[str] = Field(default_factory=list)
    obligation_severity: str = Field(default="high")
