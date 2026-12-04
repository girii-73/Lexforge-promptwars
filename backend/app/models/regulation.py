"""Corpus section and normalized clause schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class CorpusSection(BaseModel):
    """Single unmodified statutory/regulatory section ingested from corpus."""

    section_id: str = Field(..., min_length=3, max_length=120)
    jurisdiction: str = Field(..., min_length=2, max_length=16)
    jurisdiction_name: str = Field(..., min_length=2, max_length=120)
    instrument: str = Field(..., min_length=2, max_length=240)
    section_number: str = Field(..., min_length=1, max_length=120)
    verbatim_text: str = Field(..., min_length=1)
    source_url: str = Field(default="uploaded://corpus")
    source_format: str = Field(default="json")
    retrieved_at: str = Field(default="")
    source_sha256: str = Field(default="")
    attribution: str = Field(default="")
    synthetic: bool = False
    is_amended: bool = False
    amendment_label: str | None = None


class TimeBound(BaseModel):
    """Parsed numeric statutory threshold or time window from verbatim text."""

    raw_phrase: str
    value: float
    unit: str
    hours_equivalent: float | None = None
    age_years: int | None = None


class NormalizedClause(BaseModel):
    """Deontic / action-normalized representation of a retrieved corpus section."""

    clause_id: str
    section_id: str
    jurisdiction: str
    instrument: str
    section_number: str
    modality: Literal["MUST", "MUST_NOT", "MAY"]
    action: str
    obj: str
    condition: str
    time_bound: TimeBound | None = None
    char_start: int = Field(..., ge=0)
    char_end: int = Field(..., ge=1)
    verbatim_quote: str = Field(..., min_length=1)
    source_url: str
    topic_tags: list[str] = Field(default_factory=list)
    applies_to_feature: bool = True
