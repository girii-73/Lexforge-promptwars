"""Corpus-derived jurisdiction, sector, and dynamically generated demo schemas."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class Sector(StrEnum):
    """Supported industry sectors for regulatory overlay matching."""

    AI = "ai"
    FINTECH = "fintech"
    HEALTH = "health"
    EDTECH = "edtech"
    TELECOM = "telecom"
    GENERAL = "general"


class JurisdictionConfig(BaseModel):
    """Jurisdiction metadata derived dynamically from ingested corpus sections."""

    code: str = Field(..., min_length=2, max_length=16)
    name: str = Field(..., min_length=2, max_length=120)
    section_count: int = Field(default=0, ge=0)
    instruments: list[str] = Field(default_factory=list)


class PresetScenario(BaseModel):
    """Dynamically constructed demo preset derived from loaded corpus capabilities."""

    id: str
    title: str
    description: str
    feature_description: str
    jurisdictions: list[str]
    sector: Sector


class AmendmentPreset(BaseModel):
    """Dynamically generated simulated amendment preset targeting an existing corpus section."""

    id: str
    label: str
    description: str
    target_section_id: str
    operation: str
    new_text: str


class CorpusAttribution(BaseModel):
    """Provenance record for a corpus source."""

    instrument: str
    jurisdiction: str
    source_url: str
    attribution: str
    retrieved_at: str
    source_sha256: str


class ConfigResponse(BaseModel):
    """Public configuration returned by GET /api/config."""

    disclaimer: str
    corpus_source: str
    corpus_section_count: int
    jurisdictions: list[JurisdictionConfig]
    sectors: list[dict[str, str]]
    presets: list[PresetScenario]
    amendment_presets: list[AmendmentPreset]
    attributions: list[CorpusAttribution]
    max_feature_chars: int
    provider_mode: str
