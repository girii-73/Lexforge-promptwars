"""Agent 8: Report Composer — computes explainable risk score and Markdown/JSON report."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.agents.base import AgentContext, utc_now_iso
from app.models.analysis import (
    AgentTraceEvent,
    AnalysisReport,
    ConflictItem,
    ConflictType,
    FeatureProfile,
    ObligationMatrixEntry,
    ResolutionStrategy,
    RiskBreakdown,
    RiskComponent,
    Severity,
)
from app.models.jurisdiction import Sector

MANDATORY_DISCLAIMER = (
    "Informational engineering analysis only — NOT legal advice. Consult qualified regional "
    "counsel before shipping product changes. Low-confidence or unverified citations are flagged "
    "as 'needs human legal review'."
)


class ReportComposerInput(BaseModel):
    """Input schema for ReportComposerAgent."""

    provider_used: str
    feature_profile: FeatureProfile
    jurisdictions: list[str]
    sector: Sector
    matrix: list[ObligationMatrixEntry]
    conflicts: list[ConflictItem]
    resolutions: list[ResolutionStrategy]
    agent_trace: list[AgentTraceEvent] = Field(default_factory=list)
    unverified_count: int
    human_review_required: bool


def compute_risk_breakdown(
    profile: FeatureProfile,
    conflicts: list[ConflictItem],
    jurisdictions: list[str],
    unverified_count: int,
) -> RiskBreakdown:
    """Compute a transparent, additive 0-100 regulatory risk score."""
    direct_count = sum(1 for c in conflicts if c.conflict_type == ConflictType.DIRECT_CONTRADICTION)
    critical_count = sum(1 for c in conflicts if c.severity == Severity.CRITICAL)
    high_count = sum(1 for c in conflicts if c.severity == Severity.HIGH)

    conflict_points = min(35.0, critical_count * 12.0 + high_count * 7.0 + len(conflicts) * 2.0)
    contradiction_points = min(20.0, direct_count * 7.0)

    transfer_points = 0.0
    if profile.cross_border_transfers:
        transfer_points += 8.0
        if "CN" in jurisdictions:
            transfer_points += 4.0
        if "EU" in jurisdictions or "UK" in jurisdictions:
            transfer_points += 3.0
    transfer_points = min(15.0, transfer_points)

    minor_points = 0.0
    if profile.minimum_user_age is not None and profile.minimum_user_age < 18:
        minor_points += 10.0
        if "IN" in jurisdictions or "EU" in jurisdictions:
            minor_points += 5.0
    minor_points = min(15.0, minor_points)

    ai_points = 0.0
    if profile.ai_use:
        ai_points += 5.0
    if "emotion_recognition" in profile.ai_capabilities:
        ai_points += 5.0
    ai_points = min(10.0, ai_points)

    uncertainty_points = min(5.0, float(unverified_count) * 1.0)

    components = [
        RiskComponent(
            factor="Conflict Severity & Breadth",
            points=round(conflict_points, 1),
            max_points=35.0,
            explanation=f"{critical_count} critical and {high_count} high severity findings across {len(conflicts)} conflicts.",
        ),
        RiskComponent(
            factor="Direct Statutory Contradictions",
            points=round(contradiction_points, 1),
            max_points=20.0,
            explanation=f"{direct_count} direct contradiction(s) requiring architectural segmentation.",
        ),
        RiskComponent(
            factor="Cross-Border & Localization Exposure",
            points=round(transfer_points, 1),
            max_points=15.0,
            explanation=(
                f"Cross-border transfers to {', '.join(profile.transfer_destinations) or 'external vendors'}."
                if profile.cross_border_transfers
                else "No external cross-border transfers detected."
            ),
        ),
        RiskComponent(
            factor="Minor & Age-of-Consent Divergence",
            points=round(minor_points, 1),
            max_points=15.0,
            explanation=(
                f"Minimum age {profile.minimum_user_age}+ crosses divergent 13/14/16/18 legal floors."
                if profile.minimum_user_age is not None and profile.minimum_user_age < 18
                else "No minor-cohort exposure detected."
            ),
        ),
        RiskComponent(
            factor="AI & Emotion-Inference Sensitivity",
            points=round(ai_points, 1),
            max_points=10.0,
            explanation=(
                f"AI capabilities detected: {', '.join(profile.ai_capabilities) or 'general AI'}."
                if profile.ai_use
                else "No AI capabilities detected."
            ),
        ),
        RiskComponent(
            factor="Unverified Citation Uncertainty",
            points=round(uncertainty_points, 1),
            max_points=5.0,
            explanation=f"{unverified_count} corpus item(s) pending live source verification.",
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
            "Overall score = Conflict Severity (max 35) + Direct Contradictions (max 20) + "
            "Cross-Border Transfers (max 15) + Minor/Age Exposure (max 15) + AI Sensitivity (max 10) "
            "+ Citation Uncertainty (max 5)."
        ),
    )


def render_markdown_report(report: AnalysisReport) -> str:
    """Render a safe, plain-Markdown export of the structured AnalysisReport."""
    lines: list[str] = [
        f"# LexForge Regulatory Conflict Report ({report.report_id})",
        "",
        f"> **DISCLAIMER:** {report.disclaimer}",
        "",
        f"- **Generated:** {report.created_at}",
        f"- **Sector:** {report.sector.value}",
        f"- **Jurisdictions:** {', '.join(report.jurisdictions)}",
        f"- **Overall Risk Score:** {report.risk_breakdown.overall_score}/100 ({report.risk_breakdown.risk_level.value.upper()})",
        f"- **Human Legal Review Required:** {'Yes' if report.human_review_required else 'No'}",
        "",
        "## 1. Feature Profile",
        f"- **Summary:** {report.feature_profile.summary}",
        f"- **Data Categories:** {', '.join(report.feature_profile.data_categories)}",
        f"- **Purposes:** {', '.join(report.feature_profile.purposes)}",
        f"- **User Groups:** {', '.join(report.feature_profile.user_groups)}",
        f"- **Minimum User Age:** {report.feature_profile.minimum_user_age or 'Not specified'}",
        f"- **Cross-Border Transfers:** {report.feature_profile.cross_border_transfers} ({', '.join(report.feature_profile.transfer_destinations) or 'None'})",
        f"- **AI Use:** {report.feature_profile.ai_use} ({', '.join(report.feature_profile.ai_capabilities) or 'None'})",
        f"- **Retention:** {report.feature_profile.retention_label}",
        "",
        "## 2. Jurisdiction x Obligation Matrix",
        "| Jurisdiction | Provision | Status | Verification |",
        "| --- | --- | --- | --- |",
    ]
    for row in report.matrix:
        ver_label = "Verified" if row.verified else "Needs human legal review"
        lines.append(
            f"| {row.jurisdiction} | {row.instrument} ({row.article_section}) | {row.status.value} | {ver_label} |"
        )

    lines.extend(["", "## 3. Detected Conflicts"])
    for conf in report.conflicts:
        review_flag = " [NEEDS HUMAN LEGAL REVIEW]" if conf.needs_human_legal_review else ""
        lines.extend(
            [
                f"### {conf.title} ({conf.severity.value.upper()} / {conf.conflict_type.value}){review_flag}",
                f"- **Jurisdictions:** {', '.join(conf.jurisdictions)}",
                f"- **Confidence:** {int(conf.confidence * 100)}%",
                f"- **Summary:** {conf.summary}",
                f"- **Mechanism:** {conf.mechanism}",
                "- **Citations:**",
            ]
        )
        for cite in conf.citations:
            badge = "Verified" if cite.verified else "Unverified - Needs human legal review"
            lines.append(
                f"  - [{cite.jurisdiction}] {cite.instrument} {cite.article_section} ({badge}) - {cite.source_url}"
            )
        lines.append("")

    lines.extend(["## 4. Ranked Resolution Strategies"])
    for res in report.resolutions:
        lines.extend(
            [
                f"### #{res.rank}. {res.title} (`{res.strategy_type.value}`)",
                f"- **Effectiveness:** {res.effectiveness_score}/100 | **Effort:** {res.engineering_effort} | **Residual Risk:** {res.residual_risk.value}",
                f"- **Summary:** {res.summary}",
                "- **Trade-offs:** " + "; ".join(res.trade_offs),
                "",
            ]
        )

    lines.extend(["## 5. Explainable Risk Breakdown"])
    for comp in report.risk_breakdown.components:
        lines.append(f"- **{comp.factor}:** {comp.points}/{comp.max_points} — {comp.explanation}")

    return "\n".join(lines)


class ReportComposerAgent:
    """Assembles the final AnalysisReport with risk breakdown and safe Markdown export."""

    name = "ReportComposer"

    async def run(
        self,
        payload: ReportComposerInput,
        ctx: AgentContext,
    ) -> AnalysisReport:
        """Compose final validated AnalysisReport."""
        _ = ctx
        risk_breakdown = compute_risk_breakdown(
            payload.feature_profile,
            payload.conflicts,
            payload.jurisdictions,
            payload.unverified_count,
        )
        provider_literal: Literal["mock", "gemini"] = (
            "gemini" if payload.provider_used == "gemini" else "mock"
        )
        draft = AnalysisReport(
            report_id=f"LF-{uuid.uuid4().hex[:8].upper()}",
            created_at=utc_now_iso(),
            disclaimer=MANDATORY_DISCLAIMER,
            provider_used=provider_literal,
            cache_hit=False,
            feature_profile=payload.feature_profile,
            jurisdictions=payload.jurisdictions,
            sector=payload.sector,
            matrix=payload.matrix,
            conflicts=payload.conflicts,
            resolutions=payload.resolutions,
            risk_breakdown=risk_breakdown,
            agent_trace=payload.agent_trace,
            unverified_count=payload.unverified_count,
            human_review_required=payload.human_review_required,
            markdown_export="",
        )
        return draft.model_copy(update={"markdown_export": render_markdown_report(draft)})
