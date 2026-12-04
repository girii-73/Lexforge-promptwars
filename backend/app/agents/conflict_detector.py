"""Agent 5: Conflict Detector — normalizes clauses and builds formal conflict matrix + proofs."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.agents.base import AgentContext
from app.knowledge.conflict_prover import (
    normalize_sections_to_clauses,
    prove_conflicts_from_clauses,
)
from app.models.analysis import ClauseMatrixCell, ConflictItem, FeatureProfile
from app.models.jurisdiction import Sector
from app.models.regulation import CorpusSection, NormalizedClause

ROLE_PROMPT = (
    "Normalize retrieved corpus clauses into deontic actions/modalities/time bounds and "
    "construct formal pairwise conflict proofs strictly from exclusive ontology pairs."
)


class ConflictDetectorInput(BaseModel):
    """Input schema for ConflictDetectorAgent."""

    feature_profile: FeatureProfile
    jurisdictions: list[str]
    sector: Sector
    retrieved_sections: list[CorpusSection] = Field(default_factory=list)


class ConflictDetectorOutput(BaseModel):
    """Normalized clauses, clause x clause matrix, and proved conflicts."""

    normalized_clauses: list[NormalizedClause] = Field(default_factory=list)
    clause_matrix: list[ClauseMatrixCell] = Field(default_factory=list)
    conflicts: list[ConflictItem] = Field(default_factory=list)


class ConflictDetectorAgent:
    """Deterministic formal conflict matrix and proof generator over retrieved corpus sections."""

    name = "ConflictDetector"
    role_prompt = ROLE_PROMPT

    async def run(
        self,
        payload: ConflictDetectorInput,
        ctx: AgentContext,
    ) -> ConflictDetectorOutput:
        """Normalize retrieved sections and derive formal conflict matrix + proofs."""
        clauses = normalize_sections_to_clauses(
            payload.retrieved_sections,
            ctx.taxonomy,
            payload.feature_profile,
            payload.sector,
        )
        clause_matrix, conflicts = prove_conflicts_from_clauses(
            clauses=clauses,
            ontology=ctx.ontology,
            profile=payload.feature_profile,
            sector=payload.sector,
            corpus=ctx.corpus,
        )
        return ConflictDetectorOutput(
            normalized_clauses=clauses,
            clause_matrix=clause_matrix,
            conflicts=conflicts,
        )
