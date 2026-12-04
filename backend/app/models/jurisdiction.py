"""Jurisdiction, sector, and preset configuration schemas."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class Sector(StrEnum):
    """Supported industry sectors for regulatory overlay analysis."""

    FINTECH = "fintech"
    HEALTH = "health"
    EDTECH = "edtech"
    AI = "ai"
    TELECOM = "telecom"
    GENERAL = "general"


class JurisdictionConfig(BaseModel):
    """Config-driven definition for a supported regulatory jurisdiction."""

    code: str = Field(..., min_length=2, max_length=12)
    name: str = Field(..., min_length=2, max_length=100)
    region: str = Field(..., min_length=2, max_length=80)
    regulator: str = Field(..., min_length=2, max_length=160)
    data_file: str = Field(..., min_length=3, max_length=120)
    default_enabled: bool = True


class PresetScenario(BaseModel):
    """Preloaded example scenario shown in the UI."""

    id: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=2, max_length=120)
    description: str = Field(..., min_length=5, max_length=300)
    feature_description: str = Field(..., min_length=10, max_length=4000)
    jurisdictions: list[str] = Field(..., min_length=1)
    sector: Sector


class ConfigResponse(BaseModel):
    """Public configuration returned by GET /api/config."""

    jurisdictions: list[JurisdictionConfig]
    sectors: list[dict[str, str]]
    presets: list[PresetScenario]
    max_feature_chars: int
    provider_mode: str
