"""Agent 4: Sector Specialist — applies corpus-grounded sector keyword overlays."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.agents.base import AgentContext
from app.knowledge.citation_verifier import extract_verbatim_span, find_keyword_span
from app.models.analysis import FeatureProfile, ObligationMatrixEntry, ObligationStatus
from app.models.jurisdiction import Sector

_SECTOR_TAGS: dict[Sector, set[str]] = {
    Sector.FINTECH: {"retention", "localization", "regulator_audit", "erasure"},
    Sector.HEALTH: {"breach_notification", "retention", "consent_disclosure"},
    Sector.EDTECH: {"children_consent", "ai_emotion_restriction", "consent_disclosure"},
    Sector.AI: {"ai_emotion_restriction", "consent_disclosure", "children_consent"},
    Sector.TELECOM: {"breach_notification", "localization", "regulator_audit"},
    Sector.GENERAL: {"erasure", "breach_notification", "cross_border_transfer"},
}


class SectorSpecialistInput(BaseModel):
    """Input schema for SectorSpecialistAgent."""

    sector: Sector
    feature_profile: FeatureProfile
    jurisdictions: list[str]


class SectorOverlayOutput(BaseModel):
    """Sector-relevant sections retrieved from corpus."""

    sector: Sector
    overlay_section_ids: list[str] = Field(default_factory=list)
    additional_matrix_entries: list[ObligationMatrixEntry] = Field(default_factory=list)
    empty_notice: str | None = None


class SectorSpecialistAgent:
    """Retrieves sector-relevant obligations dynamically using corpus taxonomy tags."""

    name = "SectorSpecialist"
    role_prompt = "Retrieve sector-relevant obligations strictly from the provided corpus using taxonomy tags."

    async def run(
        self,
        payload: SectorSpecialistInput,
        ctx: AgentContext,
    ) -> SectorOverlayOutput:
        """Query retriever per selected jurisdiction using sector tags."""
        tags = _SECTOR_TAGS.get(payload.sector, {"erasure", "breach_notification"})
        additional: list[ObligationMatrixEntry] = []
        seen_ids: list[str] = []

        for j_code in payload.jurisdictions:
            retrieved = ctx.retriever.retrieve(
                f"{payload.sector.value} {' '.join(sorted(tags))}",
                jurisdiction=j_code,
                tags=tags,
                top_k=4,
                retrieval_log=ctx.retrieval_log,
            )
            for item in retrieved:
                sec = item.section
                if sec.section_id in seen_ids:
                    continue
                seen_ids.append(sec.section_id)
                primary_tag = (
                    item.matched_tags[0]
                    if item.matched_tags
                    else (item.all_tags[0] if item.all_tags else "consent_disclosure")
                )
                meta = ctx.taxonomy.obligations.get(primary_tag)
                keywords = list(meta["keywords"]) if meta is not None else []
                topic_label = meta["label"] if meta is not None else primary_tag
                span_start, span_end = find_keyword_span(sec, keywords)
                citation = extract_verbatim_span(sec, span_start, span_end)
                j_cfg = ctx.corpus.jurisdictions.get(sec.jurisdiction.upper())
                j_name = j_cfg.name if j_cfg else sec.jurisdiction
                additional.append(
                    ObligationMatrixEntry(
                        jurisdiction=sec.jurisdiction,
                        jurisdiction_name=j_name,
                        section_id=sec.section_id,
                        instrument=sec.instrument,
                        section_number=sec.section_number,
                        topic=f"{payload.sector.value.upper()} Overlay — {topic_label}",
                        status=ObligationStatus.RESTRICTED,
                        applicability_rationale=(
                            f"Matched {payload.sector.value} sector taxonomy tags ({', '.join(item.matched_tags or [primary_tag])})."
                        ),
                        citation=citation,
                    )
                )

        notice = "no provision found in the provided corpus" if not additional else None
        return SectorOverlayOutput(
            sector=payload.sector,
            overlay_section_ids=seen_ids,
            additional_matrix_entries=additional,
            empty_notice=notice,
        )
