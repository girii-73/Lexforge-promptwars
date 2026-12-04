"""Tests for formal ConflictProof structure and Clause x Clause compatibility matrix."""

from __future__ import annotations

from app.config import get_settings
from app.knowledge.conflict_prover import (
    load_ontology,
    normalize_sections_to_clauses,
    prove_conflicts_from_clauses,
)
from app.knowledge.retrieval import load_taxonomy
from app.models.analysis import FeatureProfile
from app.models.jurisdiction import Sector
from tests.conftest import build_synthetic_test_corpus


def test_conflict_prover_outputs_clause_matrix_and_formal_proofs() -> None:
    corpus = build_synthetic_test_corpus()
    cfg = get_settings()
    tax = load_taxonomy(cfg.taxonomy_path)
    ont = load_ontology(cfg.ontology_path)

    profile = FeatureProfile(
        summary="Global fintech AI platform",
        data_categories=["financial_payment_records", "emotion_affect_inference"],
        cross_border_transfers=True,
        ai_use=True,
        ai_capabilities=["emotion_recognition"],
        retention_period_days=1825,
        retention_label="5 years (1825 days)",
        minimum_user_age=13,
        feature_facts=[
            "Retains records for 5 years.",
            "Transfers logs across borders.",
            "Notifies breaches under 72h SLA.",
        ],
    )

    clauses = normalize_sections_to_clauses(corpus.list_sections(), tax, profile, Sector.FINTECH)
    matrix, conflicts = prove_conflicts_from_clauses(
        clauses=clauses,
        ontology=ont,
        profile=profile,
        sector=Sector.FINTECH,
        corpus=corpus,
    )

    assert len(conflicts) >= 3
    assert any(cell.relation == "conflict" for cell in matrix)

    for conf in conflicts:
        assert len(conf.proof.premises) >= 3
        assert conf.proof.premises[0].kind == "verbatim_clause"
        assert conf.proof.premises[1].kind == "verbatim_clause"
        assert conf.proof.premises[2].kind == "feature_fact"
        assert len(conf.proof.derivation_steps) >= 3
        assert conf.proof.conclusion.startswith("Cannot be satisfied simultaneously because")
