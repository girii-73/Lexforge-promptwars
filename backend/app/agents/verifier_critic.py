"""Agent 7: Verifier / Critic — deterministic Citation Verifier + Rights Guard (ZERO LLM)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.agents.base import AgentContext
from app.knowledge.citation_verifier import CitationVerifier
from app.knowledge.rights_guard import RightsGuard
from app.models.analysis import (
    CitationAuditEntry,
    ConflictItem,
    ObligationMatrixEntry,
    PolicyRequirement,
    RightsGuardEntry,
    WorkaroundProposal,
)
from app.models.regulation import NormalizedClause


class VerifierCriticInput(BaseModel):
    """Input schema for deterministic VerifierCriticAgent."""

    matrix: list[ObligationMatrixEntry]
    conflicts: list[ConflictItem]
    workarounds: list[WorkaroundProposal]
    requirements: list[PolicyRequirement]
    clauses: list[NormalizedClause]


class VerifierCriticOutput(BaseModel):
    """Strictly verified outputs plus Citation Verifier & Rights Guard audit logs."""

    verified_matrix: list[ObligationMatrixEntry] = Field(default_factory=list)
    verified_conflicts: list[ConflictItem] = Field(default_factory=list)
    verified_workarounds: list[WorkaroundProposal] = Field(default_factory=list)
    verified_requirements: list[PolicyRequirement] = Field(default_factory=list)
    citation_audit: list[CitationAuditEntry] = Field(default_factory=list)
    rights_guard_audit: list[RightsGuardEntry] = Field(default_factory=list)
    dropped_count: int = 0


class VerifierCriticAgent:
    """Runs deterministic Citation Verifier and Rights Guard without LLM involvement."""

    name = "VerifierCritic"
    role_prompt = (
        "Deterministically verify every citation against the active corpus & retrieval log, "
        "and reject/rewrite any workaround or spec weakening mandatory statutory rights."
    )

    async def run(
        self,
        payload: VerifierCriticInput,
        ctx: AgentContext,
    ) -> VerifierCriticOutput:
        """Gate all claims, obligations, conflicts, workarounds, and requirements."""
        verifier = CitationVerifier()
        retrieved_ids = ctx.retrieved_section_ids()

        (
            ver_matrix,
            ver_conflicts,
            ver_workarounds,
            ver_reqs,
            cit_audit,
            dropped_count,
        ) = verifier.gate_outputs(
            corpus=ctx.corpus,
            retrieved_section_ids=retrieved_ids,
            matrix=payload.matrix,
            conflicts=payload.conflicts,
            workarounds=payload.workarounds,
            requirements=payload.requirements,
        )

        rights_guard = RightsGuard()
        safe_workarounds, safe_reqs, rg_audit = rights_guard.guard_workarounds_and_specs(
            clauses=payload.clauses,
            workarounds=ver_workarounds,
            requirements=ver_reqs,
        )

        return VerifierCriticOutput(
            verified_matrix=ver_matrix,
            verified_conflicts=ver_conflicts,
            verified_workarounds=safe_workarounds,
            verified_requirements=safe_reqs,
            citation_audit=cit_audit,
            rights_guard_audit=rg_audit,
            dropped_count=dropped_count,
        )
