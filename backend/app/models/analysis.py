"""Schemas for verbatim citations, conflict proofs, Rights Guard, Specs, and Amendments."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.jurisdiction import CorpusAttribution, Sector
from app.models.regulation import NormalizedClause


class ConflictType(StrEnum):
    """Classification of formal legal conflicts across normalized clauses."""

    DIRECT_CONTRADICTION = "direct_contradiction"
    STRICTER_OVERLAP = "stricter_overlap"
    AMBIGUITY_GAP = "ambiguity_gap"


class Severity(StrEnum):
    """Normalized risk and severity levels."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ObligationStatus(StrEnum):
    """Jurisdictional compliance posture derived from corpus provisions."""

    PROHIBITED_OR_HIGH_RISK = "prohibited_or_high_risk"
    RESTRICTED = "restricted"
    CONDITIONAL = "conditional"
    COMPLIANT_WITH_CONTROLS = "compliant_with_controls"
    NOT_FOUND = "not_found"


class AnalysisRequest(BaseModel):
    """Validated user input for regulatory conflict analysis."""

    feature_description: str = Field(..., min_length=10, max_length=4000)
    jurisdictions: list[str] = Field(..., min_length=1, max_length=16)
    sector: Sector = Sector.GENERAL

    @field_validator("feature_description")
    @classmethod
    def validate_feature_description(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError(
                "feature_description must contain at least 10 non-whitespace characters."
            )
        return cleaned

    @field_validator("jurisdictions")
    @classmethod
    def normalize_jurisdictions(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        normalized: list[str] = []
        for raw in value:
            code = raw.strip().upper()
            if code and code not in seen:
                seen.add(code)
                normalized.append(code)
        if not normalized:
            raise ValueError("At least one jurisdiction must be selected.")
        return normalized


class FeatureProfile(BaseModel):
    """Structured technical and compliance facts extracted from feature prose."""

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
    feature_facts: list[str] = Field(default_factory=list)
    extraction_confidence: float = Field(default=0.88, ge=0.0, le=1.0)


class RetrievalLogEntry(BaseModel):
    """Per-run record of retrieval queries and returned section IDs."""

    query: str
    jurisdiction: str | None = None
    section_ids_returned: list[str] = Field(default_factory=list)


class CitationSpanRef(BaseModel):
    """Verbatim statutory citation extracted programmatically via section_id + char span."""

    section_id: str
    jurisdiction: str
    instrument: str
    section_number: str
    char_start: int = Field(..., ge=0)
    char_end: int = Field(..., ge=1)
    verbatim_quote: str = Field(..., min_length=1)
    source_url: str


class AgentClaimDraft(BaseModel):
    """Agent-produced claim referencing ONLY section_id + span (never freehand quote)."""

    claim_id: str
    section_id: str
    char_start: int = Field(..., ge=0)
    char_end: int = Field(..., ge=1)
    claimed_quote: str | None = None


class CitationAuditEntry(BaseModel):
    """Deterministic Citation Verifier gate result."""

    item_type: Literal["obligation", "conflict", "workaround", "requirement", "agent_claim"]
    item_id: str
    section_id: str
    status: Literal["verified", "rejected"]
    reason: str
    quote_preview: str = ""


class ObligationMatrixEntry(BaseModel):
    """Single row in the Jurisdiction x Obligation compliance matrix."""

    jurisdiction: str
    jurisdiction_name: str
    section_id: str
    instrument: str
    section_number: str
    topic: str
    status: ObligationStatus
    applicability_rationale: str
    citation: CitationSpanRef


class ClauseMatrixCell(BaseModel):
    """Pairwise relation cell in the formal Clause x Clause conflict matrix."""

    clause_a_id: str
    clause_b_id: str
    section_a_id: str
    section_b_id: str
    jurisdiction_a: str
    jurisdiction_b: str
    relation: Literal["conflict", "compatible", "not_applicable", "unknown"]
    conflict_id: str | None = None


class ProofPremise(BaseModel):
    """Numbered premise in a formal conflict proof."""

    premise_number: int = Field(..., ge=1)
    kind: Literal["verbatim_clause", "feature_fact"]
    text: str
    section_id: str | None = None
    verbatim_quote: str | None = None
    source_url: str | None = None


class ConflictProof(BaseModel):
    """Structured formal proof demonstrating why two clauses cannot coexist."""

    premises: list[ProofPremise] = Field(..., min_length=2)
    derivation_steps: list[str] = Field(..., min_length=1)
    conclusion: str = Field(..., min_length=10)


class ConflictItem(BaseModel):
    """Formal cross-jurisdictional conflict backed by verbatim citations and proof."""

    id: str
    title: str
    conflict_type: ConflictType
    severity: Severity
    jurisdictions: list[str]
    clause_a_id: str
    clause_b_id: str
    ontology_rule_id: str
    citations: list[CitationSpanRef] = Field(..., min_length=2)
    proof: ConflictProof
    confidence: float = Field(..., ge=0.0, le=1.0)
    dependency_section_ids: list[str] = Field(default_factory=list)


class WorkaroundProposal(BaseModel):
    """Legally defensible technical workaround citing supporting corpus sections."""

    id: str
    rank: int = Field(..., ge=1)
    status: Literal["supported", "irreducible_conflict"]
    strategy_kind: str
    title: str
    summary: str
    addresses_conflict_ids: list[str] = Field(default_factory=list)
    citations: list[CitationSpanRef] = Field(default_factory=list)
    implementation_steps: list[str] = Field(default_factory=list)
    trade_offs: list[str] = Field(default_factory=list)
    residual_risk: Severity
    engineering_effort: Literal["low", "medium", "high"]
    effectiveness_score: int = Field(..., ge=0, le=100)
    dependency_section_ids: list[str] = Field(default_factory=list)


class RightsGuardEntry(BaseModel):
    """Audit decision produced by the deterministic Rights Guard."""

    right_id: str
    topic: str
    mandatory_section_id: str
    mandatory_quote: str
    parsed_limit_hours: float | None = None
    target_item_id: str
    target_type: Literal["workaround", "requirement"]
    decision: Literal["passed", "rejected", "rewritten"]
    reason: str


class ArchitectureComponent(BaseModel):
    """Component inside the generated Compliant Architecture Spec."""

    id: str
    name: str
    zone: str
    purpose: str
    controls: list[str] = Field(default_factory=list)


class DataFlowEdge(BaseModel):
    """Directed data flow inside the Compliant Architecture Spec."""

    source: str
    target: str
    data_class: str
    safeguard: str


class CompliantArchitectureSpec(BaseModel):
    """Versioned architecture blueprint with residency zones, components, flows, and Mermaid."""

    version: int = Field(..., ge=1)
    residency_zones: list[str] = Field(default_factory=list)
    components: list[ArchitectureComponent] = Field(default_factory=list)
    data_flows: list[DataFlowEdge] = Field(default_factory=list)
    mermaid_diagram: str


class PolicyRequirement(BaseModel):
    """Numbered policy specification requirement (REQ-001...) grounded in corpus citations."""

    req_id: str
    title: str
    requirement_text: str
    citations: list[CitationSpanRef] = Field(..., min_length=1)
    linked_conflict_ids: list[str] = Field(default_factory=list)
    linked_workaround_ids: list[str] = Field(default_factory=list)
    strictest_time_bound_hours: float | None = None
    dependency_section_ids: list[str] = Field(default_factory=list)
    version_created: int = 1


class AmendmentOperation(StrEnum):
    """Supported simulated regulatory amendment operations."""

    MODIFY = "modify"
    INSERT = "insert"
    REPEAL = "repeal"


class AmendmentInput(BaseModel):
    """Simulated regulatory amendment applied to versioned corpus overlay."""

    id: str = Field(..., min_length=2, max_length=64)
    target_section_id: str = Field(..., min_length=2, max_length=120)
    operation: AmendmentOperation
    new_text: str = Field(default="")
    label: str = Field(default="SIMULATED AMENDMENT")
    jurisdiction: str | None = None
    jurisdiction_name: str | None = None
    instrument: str | None = None
    section_number: str | None = None


class AppliedAmendmentRequest(BaseModel):
    """Request payload for POST /api/amendments."""

    report_id: str | None = None
    run_id: str | None = None
    amendment: AmendmentInput


class SpecDiff(BaseModel):
    """Human-readable diff between spec v(n) and spec v(n+1) after a simulated amendment."""

    from_version: int
    to_version: int
    amendment: AmendmentInput
    label: str = "SIMULATED AMENDMENT"
    impacted_section_ids: list[str] = Field(default_factory=list)
    impacted_item_ids: list[str] = Field(default_factory=list)
    unaffected_item_ids: list[str] = Field(default_factory=list)
    new_conflict_ids: list[str] = Field(default_factory=list)
    resolved_conflict_ids: list[str] = Field(default_factory=list)
    changed_conflict_ids: list[str] = Field(default_factory=list)
    new_requirement_ids: list[str] = Field(default_factory=list)
    modified_requirement_ids: list[str] = Field(default_factory=list)
    unchanged_requirement_ids: list[str] = Field(default_factory=list)
    summary: str


class SpecVersionBundle(BaseModel):
    """Immutable snapshot of spec version v(n)."""

    version: int
    label: str
    created_at: str
    conflicts: list[ConflictItem]
    workarounds: list[WorkaroundProposal]
    architecture_spec: CompliantArchitectureSpec
    policy_requirements: list[PolicyRequirement]
    diff_from_previous: SpecDiff | None = None


class RiskComponent(BaseModel):
    """Explainable factor contributing to overall regulatory risk score."""

    factor: str
    points: float = Field(..., ge=0.0)
    max_points: float = Field(..., gt=0.0)
    explanation: str


class RiskBreakdown(BaseModel):
    """Transparent 0-100 risk score breakdown."""

    overall_score: int = Field(..., ge=0, le=100)
    risk_level: Severity
    components: list[RiskComponent]
    formula_summary: str


class AgentTraceEvent(BaseModel):
    """Transparency trace event emitted per agent / amendment checkpoint."""

    step: int
    agent_name: str
    status: Literal["started", "completed", "degraded", "failed", "skipped"]
    duration_ms: float = Field(..., ge=0.0)
    message: str
    timestamp: str


class AnalysisReport(BaseModel):
    """Final structured cross-jurisdictional regulatory analysis output."""

    report_id: str
    run_id: str
    created_at: str
    disclaimer: str
    corpus_source: str
    attributions: list[CorpusAttribution] = Field(default_factory=list)
    provider_used: Literal["mock", "gemini"]
    cache_hit: bool = False
    feature_profile: FeatureProfile
    jurisdictions: list[str]
    sector: Sector
    retrieval_log: list[RetrievalLogEntry] = Field(default_factory=list)
    normalized_clauses: list[NormalizedClause] = Field(default_factory=list)
    matrix: list[ObligationMatrixEntry] = Field(default_factory=list)
    clause_matrix: list[ClauseMatrixCell] = Field(default_factory=list)
    conflicts: list[ConflictItem] = Field(default_factory=list)
    workarounds: list[WorkaroundProposal] = Field(default_factory=list)
    architecture_spec: CompliantArchitectureSpec
    policy_requirements: list[PolicyRequirement] = Field(default_factory=list)
    spec_versions: list[SpecVersionBundle] = Field(default_factory=list)
    latest_diff: SpecDiff | None = None
    citation_audit: list[CitationAuditEntry] = Field(default_factory=list)
    rights_guard_audit: list[RightsGuardEntry] = Field(default_factory=list)
    ungrounded_dropped_count: int = Field(default=0, ge=0)
    empty_jurisdictions_notices: dict[str, str] = Field(default_factory=dict)
    risk_breakdown: RiskBreakdown
    agent_trace: list[AgentTraceEvent] = Field(default_factory=list)
    markdown_export: str
