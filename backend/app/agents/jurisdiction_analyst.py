"""Agent 3: Jurisdiction Analyst — evaluates retrieved corpus sections scoped to one jurisdiction."""

from __future__ import annotations

import json

from pydantic import BaseModel, Field

from app.agents.base import AgentContext
from app.knowledge.citation_verifier import (
    CitationVerifier,
    extract_verbatim_span,
    find_keyword_span,
)
from app.knowledge.conflict_prover import derive_query_tags
from app.knowledge.retrieval import RetrievedSection
from app.llm.base import ANTI_INJECTION_DIRECTIVE, LLMError
from app.models.analysis import (
    AgentClaimDraft,
    CitationAuditEntry,
    FeatureProfile,
    ObligationMatrixEntry,
    ObligationStatus,
)
from app.models.jurisdiction import JurisdictionConfig, Sector

ROLE_PROMPT = (
    "You are a LexForge Jurisdiction Analyst scoped strictly to one jurisdiction. "
    "Return ONLY AgentClaimDraft items referencing section_id and char_start/char_end spans "
    "present in context_data. Never write legal quotes from memory.\n\n"
    f"{ANTI_INJECTION_DIRECTIVE}"
)


class JurisdictionAnalystInput(BaseModel):
    """Input schema for a single JurisdictionAnalystAgent run."""

    jurisdiction: JurisdictionConfig
    feature_profile: FeatureProfile
    sector: Sector


class JurisdictionLLMOutput(BaseModel):
    """Schema for LLM span-only references (verified deterministically in code)."""

    claims: list[AgentClaimDraft] = Field(default_factory=list)
    notes: str = ""


class JurisdictionAnalysisOutput(BaseModel):
    """Structured compliance output for one jurisdiction."""

    jurisdiction: str
    matrix_entries: list[ObligationMatrixEntry] = Field(default_factory=list)
    retrieved_sections: list[RetrievedSection] = Field(default_factory=list)
    audit_entries: list[CitationAuditEntry] = Field(default_factory=list)
    empty_notice: str | None = None
    notes: str


def _classify_from_tags(
    tags: list[str],
    profile: FeatureProfile,
) -> tuple[ObligationStatus, str]:
    tag_set = set(tags)
    if "ai_emotion_restriction" in tag_set and profile.ai_use:
        return (
            ObligationStatus.PROHIBITED_OR_HIGH_RISK,
            "Retrieved AI/biometric restriction applies to automated or emotion-inference features.",
        )
    if "localization" in tag_set and profile.cross_border_transfers:
        return (
            ObligationStatus.RESTRICTED,
            "In-region storage mandate applies to data processed across borders.",
        )
    if (
        "children_consent" in tag_set
        and profile.minimum_user_age is not None
        and profile.minimum_user_age < 18
    ):
        return (
            ObligationStatus.RESTRICTED,
            f"Retrieved minor-consent obligation triggered by minimum age {profile.minimum_user_age}+.",
        )
    if "erasure" in tag_set or "retention" in tag_set:
        return (
            ObligationStatus.RESTRICTED,
            f"Retention ({profile.retention_label}) intersects statutory retention/erasure duties.",
        )
    if "breach_notification" in tag_set:
        return (
            ObligationStatus.COMPLIANT_WITH_CONTROLS,
            "Requires incident-response workflow complying with statutory notification window.",
        )
    return (
        ObligationStatus.CONDITIONAL,
        "Triggered based on feature data flows and retrieved corpus provisions.",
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
        top_k: int = 12,
    ) -> list[RetrievedSection]:
        """Scoped tool: query corpus strictly within assigned jurisdiction and log returned IDs."""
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
            top_k=top_k,
            retrieval_log=ctx.retrieval_log,
        )

    async def run(
        self,
        payload: JurisdictionAnalystInput,
        ctx: AgentContext,
    ) -> JurisdictionAnalysisOutput:
        """Analyze obligations for one jurisdiction using only retrieved corpus sections."""
        j_cfg = payload.jurisdiction
        retrieved = self.scoped_retrieve(j_cfg.code, payload.feature_profile, payload.sector, ctx)

        if not retrieved:
            return JurisdictionAnalysisOutput(
                jurisdiction=j_cfg.code,
                matrix_entries=[],
                retrieved_sections=[],
                empty_notice="no provision found in the provided corpus",
                notes="no provision found in the provided corpus",
            )

        entries: list[ObligationMatrixEntry] = []
        for item in retrieved:
            sec = item.section
            tags = item.all_tags or ["consent_disclosure"]
            primary_tag = tags[0]
            meta = ctx.taxonomy.obligations.get(primary_tag)
            keywords = list(meta["keywords"]) if meta is not None else []
            topic_label = (
                meta["label"] if meta is not None else primary_tag.replace("_", " ").title()
            )
            span_start, span_end = find_keyword_span(sec, keywords)
            citation = extract_verbatim_span(sec, span_start, span_end)
            status, rationale = _classify_from_tags(tags, payload.feature_profile)

            entries.append(
                ObligationMatrixEntry(
                    jurisdiction=j_cfg.code,
                    jurisdiction_name=j_cfg.name,
                    section_id=sec.section_id,
                    instrument=sec.instrument,
                    section_number=sec.section_number,
                    topic=topic_label,
                    status=status,
                    applicability_rationale=rationale,
                    citation=citation,
                )
            )

        audit_entries: list[CitationAuditEntry] = []
        if ctx.provider.mode != "mock":
            try:
                context_data = json.dumps(
                    {
                        "jurisdiction": j_cfg.model_dump(),
                        "retrieved_sections": [
                            {
                                "section_id": r.section.section_id,
                                "instrument": r.section.instrument,
                                "section_number": r.section.section_number,
                                "text_length": len(r.section.verbatim_text),
                                "verbatim_text": r.section.verbatim_text,
                            }
                            for r in retrieved
                        ],
                    },
                    ensure_ascii=True,
                )
                llm_out = await ctx.provider.generate_structured(
                    system_prompt=self.role_prompt,
                    untrusted_data="<UNTRUSTED_FEATURE_DESCRIPTION>\nStructured profile only\n</UNTRUSTED_FEATURE_DESCRIPTION>",
                    context_data=context_data,
                    response_model=JurisdictionLLMOutput,
                    budget=ctx.budget,
                    timeout_seconds=ctx.timeout_seconds,
                )
                verifier = CitationVerifier()
                _, audit_entries = verifier.verify_agent_claims(
                    llm_out.claims,
                    ctx.corpus,
                    ctx.retrieved_section_ids(),
                )
            except LLMError:
                pass

        return JurisdictionAnalysisOutput(
            jurisdiction=j_cfg.code,
            matrix_entries=entries,
            retrieved_sections=retrieved,
            audit_entries=audit_entries,
            notes=f"Mapped {len(entries)} corpus-verified obligation(s) in {j_cfg.code}.",
        )
