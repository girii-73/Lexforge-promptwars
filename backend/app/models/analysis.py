"""Analysis request, multi-agent output, conflict, resolution, and report schemas."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.jurisdiction import Sector


class ConflictType(StrEnum):
    """Classification of regulatory tension across jurisdictions."""

    DIRECT_CONTRADICTION = "direct_contradiction"
    STRICTER_OVERLAP = "stricter_overlap"
    AMBIGUITY_GAP = "ambiguity_gap"


class Severity(StrEnum):
    """Normalized severity / risk tiers."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ObligationStatus(StrEnum):
    """Jurisdictional compliance posture for a provision."""

    PROHIBITED_OR_HIGH_RISK = "prohibited_or_high_risk"
    RESTRICTED = "restricted"
    CONDITIONAL = "conditional"
    COMPLIANT_WITH_CONTROLS = "compliant_with_controls"
    NOT_TRIGGERED = "not_triggered"


class StrategyType(StrEnum):
    """Supported engineering and legal resolution archetypes."""

    GEO_FENCING = "geo_fencing"
    STRICTEST_COMMON_DENOMINATOR = "strictest_common_denominator"
    REGIONAL_DATA_ARCHITECTURE = "regional_data_architecture"
    CONSENT_FLOW_VARIANTS = "consent_flow_variants"
    FEATURE_FLAGS = "feature_flags"
    CONTRACTUAL_MECHANISMS = "contractual_mechanisms"


class AnalysisRequest(BaseModel):
    """Validated user input for regulatory conflict analysis."""

    feature_description: str = Field(..., min_length=10, max_length=4000)
    jurisdictions: list[str] = Field(..., min_length=1, max_length=12)
    sector: Sector = Sector.GENERAL

    @field_validator("feature_description")
    @classmethod
    def validate_feature_description(cls, value: str) -> str:
        """Strip whitespace and ensure non-trivial feature text."""
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError(
                "feature_description must contain at least 10 non-whitespace characters."
            )
        return cleaned

    @field_validator("jurisdictions")
    @classmethod
    def normalize_jurisdictions(cls, value: list[str]) -> list[str]:
        """Deduplicate and uppercase jurisdiction codes preserving order."""
        seen: set[str] = set()
        normalized: list[str] = []
        for raw in value:
            code = raw.strip().upper()
            if code and code not in seen:
                seen.add(code)
                normalized.append(code)
        if not normalized:
            raise ValueError("At least one valid jurisdiction must be selected.")
        return normalized


class FeatureProfile(BaseModel):
    """Structured technical/privacy profile extracted from feature prose."""

    summary: str = Field(..., min_length=5, max_length=600)
    data_categories: list[str] = Field(default_factory=list)
    data_flows: list[str] = Field(default_factory=list)
    purposes: list[str] = Field(default_factory=list)
    user_groups: list[str] = Field(default_factory=list)
    minimum_user_age: int | None = Field(default=None, ge=0, le=120)
    cross_border_transfers: bool = False
    transfer_destinations: list[str] = Field(default_factory=list)
    ai_use: bool = False
    ai_capabilities: list[str] = Field(default_factory=list)
    retention_period_days: int | None = Field(default=None, ge=0, le=36500)
    retention_label: str = "Not specified"
    security_signals: list[str] = Field(default_factory=list)
    extraction_confidence: float = Field(default=0.85, ge=0.0, le=1.0)


class ObligationMatrixEntry(BaseModel):
    """Single cell/row in the Jurisdiction x Obligation compliance matrix."""

    jurisdiction: str
    jurisdiction_name: str
    provision_id: str
    instrument: str
    article_section: str
    topic: str
    obligation_summary: str
    status: ObligationStatus
    applicability_rationale: str
    source_url: str
    verified: bool
    needs_human_legal_review: bool


class CitationRef(BaseModel):
    """Verified or flagged regulatory provision citation."""

    provision_id: str
    jurisdiction: str
    instrument: str
    article_section: str
    source_url: str
    verified: bool


class ConflictItem(BaseModel):
    """Detected cross-jurisdictional regulatory conflict or overlap."""

    id: str
    title: str
    conflict_type: ConflictType
    severity: Severity
    jurisdictions: list[str]
    citations: list[CitationRef] = Field(default_factory=list)
    summary: str
    mechanism: str
    rule_id: str | None = None
    confidence: float = Field(..., ge=0.0, le=1.0)
    verified: bool
    needs_human_legal_review: bool
    review_reason: str | None = None


class ResolutionStrategy(BaseModel):
    """Ranked architectural or procedural conflict mitigation strategy."""

    id: str
    rank: int = Field(..., ge=1)
    strategy_type: StrategyType
    title: str
    summary: str
    addresses_conflict_ids: list[str] = Field(default_factory=list)
    implementation_steps: list[str] = Field(..., min_length=1)
    trade_offs: list[str] = Field(..., min_length=1)
    residual_risk: Severity
    engineering_effort: Literal["low", "medium", "high"]
    effectiveness_score: int = Field(..., ge=0, le=100)


class RiskComponent(BaseModel):
    """Explainable factor contributing to overall regulatory risk score."""

    factor: str
    points: float = Field(..., ge=0.0)
    max_points: float = Field(..., gt=0.0)
    explanation: str


class RiskBreakdown(BaseModel):
    """Composite transparent risk assessment."""

    overall_score: int = Field(..., ge=0, le=100)
    risk_level: Severity
    components: list[RiskComponent]
    formula_summary: str


class AgentTraceEvent(BaseModel):
    """Transparency trace event emitted per agent step."""

    step: int
    agent_name: str
    status: Literal["started", "completed", "degraded", "failed", "skipped"]
    duration_ms: float = Field(..., ge=0.0)
    message: str
    timestamp: str


class AnalysisReport(BaseModel):
    """Final structured cross-jurisdictional regulatory analysis output."""

    report_id: str
    created_at: str
    disclaimer: str
    provider_used: Literal["mock", "gemini"]
    cache_hit: bool = False
    feature_profile: FeatureProfile
    jurisdictions: list[str]
    sector: Sector
    matrix: list[ObligationMatrixEntry]
    conflicts: list[ConflictItem]
    resolutions: list[ResolutionStrategy]
    risk_breakdown: RiskBreakdown
    agent_trace: list[AgentTraceEvent]
    unverified_count: int = Field(..., ge=0)
    human_review_required: bool
    markdown_export: str
