"""Agent 6: Resolution Strategist — proposes and ranks architectural/legal mitigations."""

from __future__ import annotations

import json

from pydantic import BaseModel, Field

from app.agents.base import AgentContext
from app.llm.base import ANTI_INJECTION_DIRECTIVE, LLMError
from app.models.analysis import (
    ConflictItem,
    FeatureProfile,
    ResolutionStrategy,
    Severity,
    StrategyType,
)
from app.models.jurisdiction import Sector

ROLE_PROMPT = (
    "You are the LexForge Resolution Strategist agent. Propose and rank practical engineering "
    "and legal resolution strategies (geo_fencing, strictest_common_denominator, "
    "regional_data_architecture, consent_flow_variants, feature_flags, contractual_mechanisms) "
    "with explicit trade-offs and residual risk.\n\n"
    f"{ANTI_INJECTION_DIRECTIVE}"
)


class ResolutionStrategistInput(BaseModel):
    """Input schema for ResolutionStrategistAgent."""

    feature_profile: FeatureProfile
    conflicts: list[ConflictItem]
    jurisdictions: list[str]
    sector: Sector


class ResolutionPlanOutput(BaseModel):
    """Ranked list of mitigation strategies."""

    strategies: list[ResolutionStrategy] = Field(default_factory=list)


def _build_deterministic_strategies(
    payload: ResolutionStrategistInput,
) -> list[ResolutionStrategy]:
    conflict_ids = [c.id for c in payload.conflicts]
    by_rule = {c.rule_id: c.id for c in payload.conflicts if c.rule_id}
    candidates: list[ResolutionStrategy] = []

    if "RULE-LOCALIZATION-VS-TRANSFER" in by_rule or payload.feature_profile.cross_border_transfers:
        target_ids = [
            cid
            for cid in [
                by_rule.get("RULE-LOCALIZATION-VS-TRANSFER"),
                by_rule.get("RULE-BREACH-WINDOWS"),
            ]
            if cid
        ] or conflict_ids[:2]
        candidates.append(
            ResolutionStrategy(
                id="RES-REGIONAL-ARCH",
                rank=1,
                strategy_type=StrategyType.REGIONAL_DATA_ARCHITECTURE,
                title="Regional Data Residency Pods + Anonymized Telemetry Export",
                summary=(
                    "Keep raw audio, transcripts, and payment/identity records inside regional storage pods "
                    "(CN, IN, EU, UK, US) and export only irreversibly aggregated, PII-stripped metrics to US analytics."
                ),
                addresses_conflict_ids=target_ids,
                implementation_steps=[
                    "Deploy region-pinned object and transcript stores (eu-central, ap-south, cn-north, uk, us).",
                    "Run PII redaction and irreversible aggregation locally before sending analytics events to US vendor.",
                    "Maintain 180-day local ICT logs in India and configure unified 6-hour critical incident paging.",
                ],
                trade_offs=[
                    "Higher cloud infrastructure cost and multi-region DevOps complexity.",
                    "US analytics vendor loses row-level raw call transcripts.",
                ],
                residual_risk=Severity.LOW,
                engineering_effort="high",
                effectiveness_score=94,
            )
        )

    if "RULE-AI-EMOTION-RESTRICTIONS" in by_rule or payload.feature_profile.ai_use:
        target_ids = [
            cid
            for cid in [
                by_rule.get("RULE-AI-EMOTION-RESTRICTIONS"),
                by_rule.get("RULE-AGE-OF-CONSENT"),
            ]
            if cid
        ] or conflict_ids[:2]
        candidates.append(
            ResolutionStrategy(
                id="RES-FEATURE-FLAGS",
                rank=2,
                strategy_type=StrategyType.FEATURE_FLAGS,
                title="Capability Feature Flags (Disable Emotion Inference for Minors & EU Workplace/EdTech)",
                summary=(
                    "Gate emotion recognition, behavioral profiling, and third-party analytics behind "
                    "region- and age-aware feature flags so core customer support remains operational."
                ),
                addresses_conflict_ids=target_ids,
                implementation_steps=[
                    "Disable emotion-inference classifiers for users under 18 (India DPDP) and in EU workplace/education cohorts.",
                    "Isolate caller-facing vs. employee-QA pipelines to avoid EU AI Act Art. 5(1)(f) workplace monitoring.",
                    "Display prominent AI interaction and emotion-detection notices per EU AI Act Art. 50.",
                ],
                trade_offs=[
                    "Reduces emotion-analytics feature parity across EU, India, and minor cohorts.",
                    "Requires strict feature-flag enforcement at both API gateway and inference worker.",
                ],
                residual_risk=Severity.LOW,
                engineering_effort="medium",
                effectiveness_score=90,
            )
        )

    if "RULE-AGE-OF-CONSENT" in by_rule or (
        payload.feature_profile.minimum_user_age is not None
        and payload.feature_profile.minimum_user_age < 18
    ):
        target_ids = (
            [by_rule["RULE-AGE-OF-CONSENT"]]
            if "RULE-AGE-OF-CONSENT" in by_rule
            else conflict_ids[:1]
        )
        candidates.append(
            ResolutionStrategy(
                id="RES-CONSENT-VARIANTS",
                rank=3,
                strategy_type=StrategyType.CONSENT_FLOW_VARIANTS,
                title="Jurisdiction-Aware Age Gates & Verifiable Parental Consent Flows",
                summary=(
                    "Route onboarding by user country: 18+ self-consent in India (<18 parental + no tracking), "
                    "16+ in EU (or Member-State floor), 16+ opt-in sharing in California, 14+ in China, 13+ in UK."
                ),
                addresses_conflict_ids=target_ids,
                implementation_steps=[
                    "Collect neutral age-gate verification at onboarding prior to enabling analytics or voice recording.",
                    "Trigger verifiable parental consent workflow for <18 (IN), <16 (EU default / CA sharing), and <14 (CN).",
                    "Suppress behavioral analytics SDKs automatically for minor accounts.",
                ],
                trade_offs=[
                    "Increases onboarding friction and drop-off for teen cohorts.",
                    "Requires ongoing maintenance of EU Member State age thresholds (13-16).",
                ],
                residual_risk=Severity.MEDIUM,
                engineering_effort="medium",
                effectiveness_score=87,
            )
        )

    if "RULE-ERASURE-VS-RETENTION" in by_rule or "RULE-BREACH-WINDOWS" in by_rule:
        target_ids = [
            cid
            for cid in [
                by_rule.get("RULE-ERASURE-VS-RETENTION"),
                by_rule.get("RULE-BREACH-WINDOWS"),
            ]
            if cid
        ] or conflict_ids[:2]
        candidates.append(
            ResolutionStrategy(
                id="RES-STRICTEST-DENOM",
                rank=4,
                strategy_type=StrategyType.STRICTEST_COMMON_DENOMINATOR,
                title="Strictest-Common-Denominator Retention & 6-Hour Incident SLA",
                summary=(
                    "Adopt a global 6-hour internal incident escalation playbook (satisfying CERT-In and GDPR 72h), "
                    "and decouple mandatory 5-year AML records from short-lived (30-90 day) support transcripts."
                ),
                addresses_conflict_ids=target_ids,
                implementation_steps=[
                    "Separate AML/KYC financial ledger tables (5-year immutable lock) from voice/chat transcripts (90-day TTL).",
                    "Wire automated erasure APIs for non-statutory personal data across primary DB and backups.",
                    "Configure SOC runbooks to triage and notify regional counsel within 4 hours to meet India's 6h deadline.",
                ],
                trade_offs=[
                    "Long-term customer support transcript history is unavailable for 5-year analytics.",
                    "Global 24/7 incident on-call staffing increases security operations cost.",
                ],
                residual_risk=Severity.LOW,
                engineering_effort="medium",
                effectiveness_score=86,
            )
        )

    candidates.append(
        ResolutionStrategy(
            id="RES-GEO-FENCING",
            rank=5,
            strategy_type=StrategyType.GEO_FENCING,
            title="Phased Market Geo-Fencing for High-Conflict Regions",
            summary=(
                "Launch v1 in permissive/aligned markets (US/UK) while geo-fencing China, India <18, or EU emotion "
                "analytics until regional localization pods and CAC/AI Act filings are completed."
            ),
            addresses_conflict_ids=conflict_ids,
            implementation_steps=[
                "Enforce Geo-IP and billing-country allowlists at edge API routing.",
                "Defer China rollout pending CAC standard contract / security assessment and GenAI filing.",
                "Serve transcript-only support (no emotion inference) in restricted EEA cohorts.",
            ],
            trade_offs=[
                "Delays revenue and user growth in blocked or deferred jurisdictions.",
                "VPN/traveling users require clear Terms of Service geo-scope rules.",
            ],
            residual_risk=Severity.LOW,
            engineering_effort="low",
            effectiveness_score=82,
        )
    )

    candidates.append(
        ResolutionStrategy(
            id="RES-CONTRACTUAL",
            rank=6,
            strategy_type=StrategyType.CONTRACTUAL_MECHANISMS,
            title="Standard Contractual Clauses, UK IDTA, DPAs & Transfer Impact Assessments",
            summary=(
                "Execute EU SCCs, UK Addendum/IDTA, Data Privacy Framework verification, CAC Standard Contracts, "
                "and vendor subprocessor DPAs prohibiting secondary training on customer audio."
            ),
            addresses_conflict_ids=[
                cid
                for cid in [
                    by_rule.get("RULE-LOCALIZATION-VS-TRANSFER"),
                    by_rule.get("RULE-ERASURE-VS-RETENTION"),
                ]
                if cid
            ]
            or conflict_ids[:1],
            implementation_steps=[
                "Verify US analytics vendor EU-US DPF / UK Data Bridge status or execute EU SCCs + UK IDTA.",
                "Complete Transfer Impact Assessments (TIAs) and CAC Standard Contract filings where applicable.",
                "Bind vendor via DPA propagation hooks to honor deletion requests within 30 days.",
            ],
            trade_offs=[
                "Contractual safeguards alone cannot override hard localization mandates (e.g. China CIIO or RBI payment data).",
                "Significant legal review and procurement cycle lead time.",
            ],
            residual_risk=Severity.MEDIUM,
            engineering_effort="low",
            effectiveness_score=74,
        )
    )

    candidates.sort(key=lambda s: (-s.effectiveness_score, s.id))
    return [s.model_copy(update={"rank": idx + 1}) for idx, s in enumerate(candidates)]


class ResolutionStrategistAgent:
    """Proposes and ranks mitigation architectures across all six strategy types."""

    name = "ResolutionStrategist"
    role_prompt = ROLE_PROMPT

    async def run(
        self,
        payload: ResolutionStrategistInput,
        ctx: AgentContext,
    ) -> ResolutionPlanOutput:
        """Return ranked ResolutionStrategy list."""
        strategies = _build_deterministic_strategies(payload)
        deterministic = ResolutionPlanOutput(strategies=strategies)

        if ctx.provider.mode == "mock":
            return deterministic

        try:
            context_data = json.dumps(
                {
                    "jurisdictions": payload.jurisdictions,
                    "sector": payload.sector.value,
                    "conflicts": [c.model_dump() for c in payload.conflicts],
                    "deterministic_fallback": deterministic.model_dump(),
                },
                ensure_ascii=True,
            )
            return await ctx.provider.generate_structured(
                system_prompt=self.role_prompt,
                untrusted_data="<UNTRUSTED_FEATURE_DESCRIPTION>\nStructured conflict summary\n</UNTRUSTED_FEATURE_DESCRIPTION>",
                context_data=context_data,
                response_model=ResolutionPlanOutput,
                budget=ctx.budget,
                timeout_seconds=ctx.timeout_seconds,
            )
        except LLMError:
            return deterministic
