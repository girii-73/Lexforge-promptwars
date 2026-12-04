"""Agent 7: Verifier/Critic — rejects ungrounded citations and flags unverified claims."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.agents.base import AgentContext
from app.llm.base import ANTI_INJECTION_DIRECTIVE
from app.models.analysis import CitationRef, ConflictItem, ObligationMatrixEntry
from app.models.regulation import RegulationProvision

ROLE_PROMPT = (
    "You are the LexForge Verifier/Critic agent. Cross-check every regulatory claim and matrix row "
    "against the ground-truth corpus. Reject any claim lacking a valid provision citation, and "
    "lower confidence and flag 'needs human legal review' on unverified or weak claims.\n\n"
    f"{ANTI_INJECTION_DIRECTIVE}"
)


class VerifierCriticInput(BaseModel):
    """Input schema for VerifierCriticAgent."""

    matrix: list[ObligationMatrixEntry]
    conflicts: list[ConflictItem]


class VerifierCriticOutput(BaseModel):
    """Verified matrix, filtered conflicts, and audit counters."""

    verified_matrix: list[ObligationMatrixEntry] = Field(default_factory=list)
    verified_conflicts: list[ConflictItem] = Field(default_factory=list)
    rejected_claims_count: int = 0
    unverified_count: int = 0
    human_review_required: bool = False


class VerifierCriticAgent:
    """Enforces citation grounding and verification guardrails."""

    name = "VerifierCritic"
    role_prompt = ROLE_PROMPT

    def lookup_ground_truth(
        self,
        provision_id: str,
        ctx: AgentContext,
    ) -> RegulationProvision | None:
        """Scoped tool: verify whether a provision ID exists in the loaded corpus."""
        return ctx.corpus.get_provision(provision_id)

    async def run(
        self,
        payload: VerifierCriticInput,
        ctx: AgentContext,
    ) -> VerifierCriticOutput:
        """Verify all matrix entries and conflict claims against corpus provisions."""
        verified_matrix: list[ObligationMatrixEntry] = []
        seen_matrix_keys: set[tuple[str, str]] = set()
        unverified_count = 0

        for entry in payload.matrix:
            prov = self.lookup_ground_truth(entry.provision_id, ctx)
            if prov is None:
                continue
            key = (entry.jurisdiction, prov.id)
            if key in seen_matrix_keys:
                continue
            seen_matrix_keys.add(key)

            needs_review = (not prov.verified) or entry.needs_human_legal_review
            if not prov.verified:
                unverified_count += 1
            verified_matrix.append(
                entry.model_copy(
                    update={
                        "instrument": prov.instrument,
                        "article_section": prov.article_section,
                        "source_url": prov.source_url,
                        "verified": prov.verified,
                        "needs_human_legal_review": needs_review,
                    }
                )
            )

        verified_conflicts: list[ConflictItem] = []
        rejected_claims_count = 0

        for conflict in payload.conflicts:
            grounded_citations: list[CitationRef] = []
            for cite in conflict.citations:
                prov = self.lookup_ground_truth(cite.provision_id, ctx)
                if prov is None:
                    continue
                grounded_citations.append(
                    CitationRef(
                        provision_id=prov.id,
                        jurisdiction=prov.jurisdiction,
                        instrument=prov.instrument,
                        article_section=prov.article_section,
                        source_url=prov.source_url,
                        verified=prov.verified,
                    )
                )

            # Reject any claim without at least one valid corpus citation.
            if not grounded_citations:
                rejected_claims_count += 1
                continue

            all_verified = all(c.verified for c in grounded_citations)
            confidence = conflict.confidence
            needs_review = conflict.needs_human_legal_review
            reason = conflict.review_reason

            if not all_verified:
                confidence = round(min(confidence, 0.72), 2)
                needs_review = True
                unverified_count += sum(1 for c in grounded_citations if not c.verified)
                if not reason:
                    reason = (
                        "Cites one or more provisions pending live official-source verification; "
                        "needs human legal review."
                    )
            elif confidence < 0.8:
                needs_review = True
                if not reason:
                    reason = "Low model confidence (< 0.80); needs human legal review."

            verified_conflicts.append(
                conflict.model_copy(
                    update={
                        "citations": grounded_citations,
                        "jurisdictions": sorted({c.jurisdiction for c in grounded_citations}),
                        "confidence": confidence,
                        "verified": all_verified,
                        "needs_human_legal_review": needs_review,
                        "review_reason": reason,
                    }
                )
            )

        human_review_required = (
            unverified_count > 0
            or any(c.needs_human_legal_review for c in verified_conflicts)
            or any(m.needs_human_legal_review for m in verified_matrix)
        )

        return VerifierCriticOutput(
            verified_matrix=verified_matrix,
            verified_conflicts=verified_conflicts,
            rejected_claims_count=rejected_claims_count,
            unverified_count=unverified_count,
            human_review_required=human_review_required,
        )
