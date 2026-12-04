"""Agent 4: Sector Specialist — applies fintech, health, edtech, AI, and telecom overlays."""

from __future__ import annotations

import json

from pydantic import BaseModel, Field

from app.agents.base import AgentContext
from app.llm.base import ANTI_INJECTION_DIRECTIVE, LLMError
from app.models.analysis import FeatureProfile, ObligationMatrixEntry, ObligationStatus
from app.models.jurisdiction import Sector
from app.models.regulation import RegulationProvision

ROLE_PROMPT = (
    "You are the LexForge Sector Specialist agent. Identify sector-specific regulatory overlays "
    "(fintech AML/localization, health PHI/BAA, edtech FERPA/COPPA/AI bans, AI transparency/filings, "
    "telecom call-recording confidentiality) across the selected jurisdictions.\n\n"
    f"{ANTI_INJECTION_DIRECTIVE}"
)

_SECTOR_NOTES: dict[Sector, list[str]] = {
    Sector.FINTECH: [
        "FinTech AML/BSA/AMLD4 5-year recordkeeping creates strict conflict boundaries against blanket data deletion.",
        "Payment transaction data triggers India RBI 2018 localization and rapid CERT-In 6h incident reporting.",
    ],
    Sector.HEALTH: [
        "Health/wellness voice transcripts and emotion data trigger HIPAA BAA gates (US) and GDPR Art. 9 special-category explicit consent (EU/UK).",
    ],
    Sector.EDTECH: [
        "EdTech emotion inference in education institutions triggers EU AI Act Art. 5(1)(f) outright prohibition (outside medical/safety exceptions).",
        "Student analytics sharing triggers US FERPA consent, COPPA <13 parental consent, and India DPDP s.9 <18 tracking bans.",
    ],
    Sector.AI: [
        "AI voice & emotion systems trigger EU AI Act Art. 50 transparency disclosures and workplace/education boundary risk under Art. 5(1)(f).",
        "Public-facing generative AI deployments in China trigger CAC GenAI filing and content-labeling duties.",
    ],
    Sector.TELECOM: [
        "Voice call recording and telecom metadata trigger EU ePrivacy Art. 5 interception consent and India CERT-In 6h/180-day logging duties.",
    ],
    Sector.GENERAL: [
        "General consumer SaaS still inherits cross-sector age-of-consent, cross-border transfer, erasure, and breach-window obligations.",
    ],
}


class SectorSpecialistInput(BaseModel):
    """Input schema for SectorSpecialistAgent."""

    sector: Sector
    feature_profile: FeatureProfile
    jurisdictions: list[str]


class SectorOverlayOutput(BaseModel):
    """Output schema containing sector-specific obligations and notes."""

    sector: Sector
    overlay_provision_ids: list[str] = Field(default_factory=list)
    overlay_notes: list[str] = Field(default_factory=list)
    additional_matrix_entries: list[ObligationMatrixEntry] = Field(default_factory=list)


class SectorSpecialistAgent:
    """Evaluates sector-specific regulatory overlays across selected jurisdictions."""

    name = "SectorSpecialist"
    role_prompt = ROLE_PROMPT

    def lookup_sector_provisions(
        self,
        sector: Sector,
        jurisdictions: list[str],
        ctx: AgentContext,
    ) -> list[RegulationProvision]:
        """Scoped tool: fetch provisions tagged with the active sector overlay."""
        target_j = {j.upper() for j in jurisdictions}
        matches: list[RegulationProvision] = []
        for prov in ctx.corpus.list_provisions(list(target_j)):
            if sector.value in prov.sector_overlays:
                matches.append(prov)
        return matches

    async def run(
        self,
        payload: SectorSpecialistInput,
        ctx: AgentContext,
    ) -> SectorOverlayOutput:
        """Produce sector overlay obligations and advisory notes."""
        provs = self.lookup_sector_provisions(payload.sector, payload.jurisdictions, ctx)
        additional_entries: list[ObligationMatrixEntry] = []

        for prov in provs:
            j_cfg = ctx.corpus.jurisdictions.get(prov.jurisdiction.upper())
            j_name = j_cfg.name if j_cfg else prov.jurisdiction
            status = (
                ObligationStatus.PROHIBITED_OR_HIGH_RISK
                if prov.obligation_severity == "critical"
                else ObligationStatus.RESTRICTED
            )
            additional_entries.append(
                ObligationMatrixEntry(
                    jurisdiction=prov.jurisdiction,
                    jurisdiction_name=j_name,
                    provision_id=prov.id,
                    instrument=prov.instrument,
                    article_section=prov.article_section,
                    topic=f"{payload.sector.value.upper()} Sector Overlay",
                    obligation_summary=prov.paraphrased_obligation,
                    status=status,
                    applicability_rationale=(
                        f"Triggered by {payload.sector.value} sector overlay rules."
                    ),
                    source_url=prov.source_url,
                    verified=prov.verified,
                    needs_human_legal_review=not prov.verified,
                )
            )

        deterministic = SectorOverlayOutput(
            sector=payload.sector,
            overlay_provision_ids=[p.id for p in provs],
            overlay_notes=_SECTOR_NOTES.get(payload.sector, []),
            additional_matrix_entries=additional_entries,
        )

        if ctx.provider.mode == "mock":
            return deterministic

        try:
            context_data = json.dumps(
                {
                    "sector": payload.sector.value,
                    "feature_profile": payload.feature_profile.model_dump(),
                    "deterministic_fallback": deterministic.model_dump(),
                },
                ensure_ascii=True,
            )
            return await ctx.provider.generate_structured(
                system_prompt=self.role_prompt,
                untrusted_data="<UNTRUSTED_FEATURE_DESCRIPTION>\nStructured profile only\n</UNTRUSTED_FEATURE_DESCRIPTION>",
                context_data=context_data,
                response_model=SectorOverlayOutput,
                budget=ctx.budget,
                timeout_seconds=ctx.timeout_seconds,
            )
        except LLMError:
            return deterministic
