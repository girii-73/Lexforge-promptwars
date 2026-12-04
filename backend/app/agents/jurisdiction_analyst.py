"""Agent 3: Jurisdiction Analyst — evaluates provisions scoped to one jurisdiction."""

from __future__ import annotations

import json

from pydantic import BaseModel, Field

from app.agents.base import AgentContext
from app.knowledge.retrieval import RetrievedProvision
from app.knowledge.rules_engine import derive_query_tags
from app.llm.base import ANTI_INJECTION_DIRECTIVE, LLMError
from app.models.analysis import FeatureProfile, ObligationMatrixEntry, ObligationStatus
from app.models.jurisdiction import JurisdictionConfig, Sector
from app.models.regulation import RegulationProvision

ROLE_PROMPT = (
    "You are a LexForge Jurisdiction Analyst agent scoped strictly to one jurisdiction. "
    "Map the structured FeatureProfile against retrieved statutory provisions for your "
    "assigned jurisdiction and classify each obligation status conservatively.\n\n"
    f"{ANTI_INJECTION_DIRECTIVE}"
)


class JurisdictionAnalystInput(BaseModel):
    """Input schema for a single JurisdictionAnalystAgent run."""

    jurisdiction: JurisdictionConfig
    feature_profile: FeatureProfile
    sector: Sector


class JurisdictionAnalysisOutput(BaseModel):
    """Structured compliance output for one jurisdiction."""

    jurisdiction: str
    matrix_entries: list[ObligationMatrixEntry] = Field(default_factory=list)
    retrieved_provision_ids: list[str] = Field(default_factory=list)
    notes: str


def _classify_obligation(
    prov: RegulationProvision,
    profile: FeatureProfile,
    sector: Sector,
) -> tuple[ObligationStatus, str]:
    tags = set(prov.topic_tags)
    if "prohibited_ai" in tags and "emotion_recognition" in profile.ai_capabilities:
        if sector == Sector.EDTECH or "workplace_staff" in profile.user_groups:
            return (
                ObligationStatus.PROHIBITED_OR_HIGH_RISK,
                "Emotion inference in workplace/education triggers EU AI Act Art. 5(1)(f) prohibition.",
            )
        return (
            ObligationStatus.RESTRICTED,
            "Customer emotion recognition faces strict scope boundary checks against workplace agent monitoring.",
        )

    if (
        "age_of_consent" in tags
        and profile.minimum_user_age is not None
        and profile.minimum_user_age < 18
    ):
        if prov.jurisdiction == "IN":
            return (
                ObligationStatus.PROHIBITED_OR_HIGH_RISK,
                f"Feature allows {profile.minimum_user_age}+ users; India DPDP s.9 bans tracking/monitoring of <18.",
            )
        if prov.jurisdiction == "CN" and profile.minimum_user_age < 14:
            return (
                ObligationStatus.RESTRICTED,
                f"Age {profile.minimum_user_age}+ requires guardian consent & specialized rules (<14).",
            )
        if prov.jurisdiction == "EU" and profile.minimum_user_age < 16:
            return (
                ObligationStatus.RESTRICTED,
                f"Age {profile.minimum_user_age}+ falls below GDPR Art. 8 default 16 threshold in many EU states.",
            )
        if prov.jurisdiction == "US" and profile.minimum_user_age < 16 and "vendor_sharing" in tags:
            return (
                ObligationStatus.RESTRICTED,
                "CCPA § 1798.120(c) requires affirmative opt-in to sell/share data of consumers aged 13-15.",
            )
        return (
            ObligationStatus.CONDITIONAL,
            f"Age {profile.minimum_user_age}+ triggers parental/teen consent verification rules.",
        )

    if "cross_border_transfer" in tags and profile.cross_border_transfers:
        if prov.jurisdiction in {"CN", "IN"} and prov.obligation_severity == "critical":
            return (
                ObligationStatus.RESTRICTED,
                "Cross-border transfers trigger local storage / security assessment gates.",
            )
        return (
            ObligationStatus.CONDITIONAL,
            "Cross-border transfers require SCCs/IDTA/DPF adequacy and Transfer Impact Assessment.",
        )

    if "erasure" in tags and (profile.retention_period_days or 0) >= 365:
        return (
            ObligationStatus.RESTRICTED,
            f"Retention ({profile.retention_label}) must support deletion requests unless exempt by statute.",
        )

    if "breach_notification" in tags:
        return (
            ObligationStatus.COMPLIANT_WITH_CONTROLS,
            "Requires incident alerting SLA aligned with regional statutory reporting window.",
        )

    if "biometric" in tags and "voice_audio_biometrics" in profile.data_categories:
        return (
            ObligationStatus.RESTRICTED,
            "Voiceprint/biometric or special-category inference requires explicit consent.",
        )

    if (
        ("aml" in tags or "payment_data" in tags)
        and sector != Sector.FINTECH
        and "financial_identity_payment_data" not in profile.data_categories
    ):
        return (
            ObligationStatus.NOT_TRIGGERED,
            "AML and payment localization duties apply only to obliged financial/payment records.",
        )

    return (
        ObligationStatus.CONDITIONAL,
        "Triggered based on feature data flows and regional compliance controls.",
    )


class JurisdictionAnalystAgent:
    """Scoped analyst agent executing for a single target jurisdiction."""

    name = "JurisdictionAnalyst"
    role_prompt = ROLE_PROMPT

    def scoped_retrieve(
        self,
        jurisdiction_code: str,
        profile: FeatureProfile,
        sector: Sector,
        ctx: AgentContext,
        top_k: int = 6,
    ) -> list[RetrievedProvision]:
        """Scoped tool: query corpus strictly within the assigned jurisdiction."""
        tags = derive_query_tags(profile, sector)
        query_text = " ".join(
            [
                profile.summary,
                " ".join(profile.data_categories),
                " ".join(profile.ai_capabilities),
                " ".join(profile.purposes),
                profile.retention_label,
                sector.value,
            ]
        )
        return ctx.retriever.retrieve(
            query_text,
            jurisdiction=jurisdiction_code,
            tags=tags,
            sector=sector.value,
            top_k=top_k,
        )

    async def run(
        self,
        payload: JurisdictionAnalystInput,
        ctx: AgentContext,
    ) -> JurisdictionAnalysisOutput:
        """Analyze obligations for one jurisdiction using scoped retrieval + LLM/fallback."""
        j_cfg = payload.jurisdiction
        retrieved = self.scoped_retrieve(j_cfg.code, payload.feature_profile, payload.sector, ctx)

        deterministic_entries: list[ObligationMatrixEntry] = []
        for item in retrieved:
            prov = item.provision
            status, rationale = _classify_obligation(prov, payload.feature_profile, payload.sector)
            if status == ObligationStatus.NOT_TRIGGERED:
                continue
            deterministic_entries.append(
                ObligationMatrixEntry(
                    jurisdiction=j_cfg.code,
                    jurisdiction_name=j_cfg.name,
                    provision_id=prov.id,
                    instrument=prov.instrument,
                    article_section=prov.article_section,
                    topic=prov.topic_tags[0].replace("_", " ").title(),
                    obligation_summary=prov.paraphrased_obligation,
                    status=status,
                    applicability_rationale=rationale,
                    source_url=prov.source_url,
                    verified=prov.verified,
                    needs_human_legal_review=not prov.verified,
                )
            )

        deterministic_output = JurisdictionAnalysisOutput(
            jurisdiction=j_cfg.code,
            matrix_entries=deterministic_entries,
            retrieved_provision_ids=[item.provision.id for item in retrieved],
            notes=f"Evaluated {len(deterministic_entries)} applicable provisions for {j_cfg.name}.",
        )

        if ctx.provider.mode == "mock":
            return deterministic_output

        try:
            context_data = json.dumps(
                {
                    "jurisdiction": j_cfg.model_dump(),
                    "feature_profile": payload.feature_profile.model_dump(),
                    "deterministic_fallback": deterministic_output.model_dump(),
                },
                ensure_ascii=True,
            )
            return await ctx.provider.generate_structured(
                system_prompt=self.role_prompt,
                untrusted_data="<UNTRUSTED_FEATURE_DESCRIPTION>\nStructured profile only\n</UNTRUSTED_FEATURE_DESCRIPTION>",
                context_data=context_data,
                response_model=JurisdictionAnalysisOutput,
                budget=ctx.budget,
                timeout_seconds=ctx.timeout_seconds,
            )
        except LLMError:
            return deterministic_output
