"""Agent 8: Report Composer — compiles formal specs, proofs, risk breakdown, and Markdown."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.agents.base import AgentContext, utc_now_iso
from app.config import MANDATORY_DISCLAIMER
from app.models.analysis import (
    AgentTraceEvent,
    AnalysisReport,
    CitationAuditEntry,
    ClauseMatrixCell,
    CompliantArchitectureSpec,
    ConflictItem,
    ConflictType,
    FeatureProfile,
    ObligationMatrixEntry,
    PolicyRequirement,
    RetrievalLogEntry,
    RightsGuardEntry,
    RiskBreakdown,
    RiskComponent,
    Severity,
    SpecVersionBundle,
    WorkaroundProposal,
)
from app.models.jurisdiction import Sector
from app.models.regulation import NormalizedClause


class ReportComposerInput(BaseModel):
    """Input schema for ReportComposerAgent."""

    run_id: str
    provider_used: str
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
    citation_audit: list[CitationAuditEntry] = Field(default_factory=list)
    rights_guard_audit: list[RightsGuardEntry] = Field(default_factory=list)
    ungrounded_dropped_count: int = 0
    empty_jurisdictions_notices: dict[str, str] = Field(default_factory=dict)
    agent_trace: list[AgentTraceEvent] = Field(default_factory=list)


def compute_risk_breakdown(
    profile: FeatureProfile,
    conflicts: list[ConflictItem],
    jurisdictions: list[str],
) -> RiskBreakdown:
    """Compute a transparent, additive 0-100 risk score."""
    direct_count = sum(1 for c in conflicts if c.conflict_type == ConflictType.DIRECT_CONTRADICTION)
    critical_count = sum(1 for c in conflicts if c.severity == Severity.CRITICAL)
    high_count = sum(1 for c in conflicts if c.severity == Severity.HIGH)

    conflict_points = min(40.0, critical_count * 12.0 + high_count * 8.0 + len(conflicts) * 3.0)
    contradiction_points = min(20.0, direct_count * 7.0)
    transfer_points = 15.0 if profile.cross_border_transfers else 0.0
    minor_points = (
        15.0 if (profile.minimum_user_age is not None and profile.minimum_user_age < 18) else 0.0
    )
    ai_points = 10.0 if profile.ai_use else 0.0

    components = [
        RiskComponent(
            factor="Verified Conflict Severity & Breadth",
            points=round(conflict_points, 1),
            max_points=40.0,
            explanation=f"{critical_count} critical and {high_count} high conflict(s) proved across {len(conflicts)} pair(s).",
        ),
        RiskComponent(
            factor="Direct Statutory Contradictions",
            points=round(contradiction_points, 1),
            max_points=20.0,
            explanation=f"{direct_count} direct contradiction(s) across {len(jurisdictions)} jurisdiction(s).",
        ),
        RiskComponent(
            factor="Cross-Border Transfer & Localization Exposure",
            points=round(transfer_points, 1),
            max_points=15.0,
            explanation=(
                "Cross-border transfers trigger regional storage & transfer controls."
                if profile.cross_border_transfers
                else "No cross-border transfer flows detected."
            ),
        ),
        RiskComponent(
            factor="Minor & Age-of-Consent Divergence",
            points=round(minor_points, 1),
            max_points=15.0,
            explanation=(
                f"Minimum age {profile.minimum_user_age}+ intersects statutory minor rules."
                if minor_points > 0
                else "No minor age threshold triggered."
            ),
        ),
        RiskComponent(
            factor="AI & Emotion-Inference Restrictions",
            points=round(ai_points, 1),
            max_points=10.0,
            explanation=(
                f"AI capabilities: {', '.join(profile.ai_capabilities) or 'general AI'}."
                if ai_points > 0
                else "No AI processing triggered."
            ),
        ),
    ]

    overall_score = min(100, round(sum(c.points for c in components)))
    if overall_score >= 75:
        risk_level = Severity.CRITICAL
    elif overall_score >= 50:
        risk_level = Severity.HIGH
    elif overall_score >= 25:
        risk_level = Severity.MEDIUM
    else:
        risk_level = Severity.LOW

    return RiskBreakdown(
        overall_score=overall_score,
        risk_level=risk_level,
        components=components,
        formula_summary=(
            "Overall score = Conflict Severity (max 40) + Direct Contradictions (max 20) + "
            "Cross-Border Exposure (max 15) + Minor Exposure (max 15) + AI Sensitivity (max 10)."
        ),
    )


def render_markdown_report(report: AnalysisReport) -> str:
    """Render safe plain Markdown report with disclaimer, corpus source, proofs, and specs."""
    lines: list[str] = [
        f"# LexForge Compliance-Engineering Report ({report.report_id})",
        "",
        f"> **DISCLAIMER:** {report.disclaimer}",
        "",
        f"- **Corpus Source:** {report.corpus_source}",
        f"- **Generated:** {report.created_at}",
        f"- **Spec Version:** v{report.architecture_spec.version}",
        f"- **Sector:** {report.sector.value}",
        f"- **Jurisdictions:** {', '.join(report.jurisdictions)}",
        f"- **Overall Risk Score:** {report.risk_breakdown.overall_score}/100 ({report.risk_breakdown.risk_level.value.upper()})",
        f"- **Citation Verifier Dropped:** {report.ungrounded_dropped_count} item(s)",
        "",
        "## 1. Feature Profile",
        f"- **Summary:** {report.feature_profile.summary}",
        f"- **Data Categories:** {', '.join(report.feature_profile.data_categories)}",
        f"- **Cross-Border Transfers:** {report.feature_profile.cross_border_transfers}",
        f"- **Retention:** {report.feature_profile.retention_label}",
        "",
        "## 2. Formal Conflict Proofs",
    ]
    for conf in report.conflicts:
        lines.extend(
            [
                f"### {conf.id}: {conf.title} ({conf.severity.value.upper()} / {conf.conflict_type.value})",
                "**Premises:**",
            ]
        )
        for prem in conf.proof.premises:
            if prem.kind == "verbatim_clause":
                lines.append(
                    f'- P{prem.premise_number} [{prem.section_id}]: "{prem.verbatim_quote}" ({prem.source_url})'
                )
            else:
                lines.append(f"- P{prem.premise_number} [Feature Fact]: {prem.text}")
        lines.append("**Derivation:**")
        for step in conf.proof.derivation_steps:
            lines.append(f"- {step}")
        lines.extend([f"**Conclusion:** {conf.proof.conclusion}", ""])

    lines.extend(["## 3. Technical Workarounds"])
    for wk in report.workarounds:
        lines.extend(
            [
                f"### #{wk.rank}. {wk.title} (`{wk.status}`)",
                f"- **Summary:** {wk.summary}",
                *[
                    f'- **Citation [{c.section_id}]:** "{c.verbatim_quote}" ({c.source_url})'
                    for c in wk.citations
                ],
                "",
            ]
        )

    lines.extend(
        [
            f"## 4. Compliant Architecture Spec (v{report.architecture_spec.version})",
            "```mermaid",
            report.architecture_spec.mermaid_diagram,
            "```",
            "",
            "## 5. Policy Specification Requirements",
        ]
    )
    for req in report.policy_requirements:
        cites = "; ".join(f'[{c.section_id}] "{c.verbatim_quote[:120]}..."' for c in req.citations)
        lines.append(
            f"- **{req.req_id} — {req.title}:** {req.requirement_text} (Citations: {cites})"
        )

    if report.latest_diff is not None:
        lines.extend(
            [
                "",
                f"## 6. Latest Spec Diff ({report.latest_diff.label}: v{report.latest_diff.from_version} -> v{report.latest_diff.to_version})",
                f"- {report.latest_diff.summary}",
            ]
        )

    return "\n".join(lines)


class ReportComposerAgent:
    """Composes final AnalysisReport, SpecVersionBundle v1, and safe Markdown export."""

    name = "ReportComposer"

    async def run(
        self,
        payload: ReportComposerInput,
        ctx: AgentContext,
    ) -> AnalysisReport:
        """Assemble final verified AnalysisReport."""
        risk_breakdown = compute_risk_breakdown(
            payload.feature_profile,
            payload.conflicts,
            payload.jurisdictions,
        )
        provider_literal: Literal["mock", "gemini"] = (
            "gemini" if payload.provider_used == "gemini" else "mock"
        )
        now_iso = utc_now_iso()
        v1_bundle = SpecVersionBundle(
            version=1,
            label="v1 (Initial Verified Baseline)",
            created_at=now_iso,
            conflicts=payload.conflicts,
            workarounds=payload.workarounds,
            architecture_spec=payload.architecture_spec,
            policy_requirements=payload.policy_requirements,
            diff_from_previous=None,
        )
        draft = AnalysisReport(
            report_id=f"LF-{uuid.uuid4().hex[:8].upper()}",
            run_id=payload.run_id,
            created_at=now_iso,
            disclaimer=MANDATORY_DISCLAIMER,
            corpus_source=ctx.corpus.corpus_source,
            attributions=ctx.corpus.attributions,
            provider_used=provider_literal,
            cache_hit=False,
            feature_profile=payload.feature_profile,
            jurisdictions=payload.jurisdictions,
            sector=payload.sector,
            retrieval_log=payload.retrieval_log,
            normalized_clauses=payload.normalized_clauses,
            matrix=payload.matrix,
            clause_matrix=payload.clause_matrix,
            conflicts=payload.conflicts,
            workarounds=payload.workarounds,
            architecture_spec=payload.architecture_spec,
            policy_requirements=payload.policy_requirements,
            spec_versions=[v1_bundle],
            latest_diff=None,
            citation_audit=payload.citation_audit,
            rights_guard_audit=payload.rights_guard_audit,
            ungrounded_dropped_count=payload.ungrounded_dropped_count,
            empty_jurisdictions_notices=payload.empty_jurisdictions_notices,
            risk_breakdown=risk_breakdown,
            agent_trace=payload.agent_trace,
            markdown_export="",
        )
        return draft.model_copy(update={"markdown_export": render_markdown_report(draft)})
