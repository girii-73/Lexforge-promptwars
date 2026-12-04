"""Adversarial tests for deterministic Rights Guard (mandatory rights & strict numeric windows)."""

from __future__ import annotations

from app.config import get_settings
from app.knowledge.conflict_prover import normalize_sections_to_clauses
from app.knowledge.retrieval import load_taxonomy
from app.knowledge.rights_guard import RightsGuard
from app.models.analysis import (
    CitationSpanRef,
    FeatureProfile,
    PolicyRequirement,
    Severity,
    WorkaroundProposal,
)
from app.models.jurisdiction import Sector
from tests.conftest import build_synthetic_test_corpus


def _make_workaround(wk_id: str, summary: str, strategy_kind: str = "custom") -> WorkaroundProposal:
    return WorkaroundProposal(
        id=wk_id,
        rank=1,
        status="supported",
        strategy_kind=strategy_kind,
        title=wk_id,
        summary=summary,
        addresses_conflict_ids=["CONF-1"],
        citations=[
            CitationSpanRef(
                section_id="ALPHA-ACT-SEC-1",
                jurisdiction="ALPHA",
                instrument="Alpha Code",
                section_number="Section 1",
                char_start=0,
                char_end=20,
                verbatim_quote="Right to erasure",
                source_url="synthetic://alpha/sec-1",
            )
        ],
        implementation_steps=[summary],
        trade_offs=["None"],
        residual_risk=Severity.LOW,
        engineering_effort="low",
        effectiveness_score=80,
        dependency_section_ids=["ALPHA-ACT-SEC-1"],
    )


def test_rights_guard_rejects_adversarial_weakening_and_convenience_strategies() -> None:
    corpus = build_synthetic_test_corpus()
    tax = load_taxonomy(get_settings().taxonomy_path)
    profile = FeatureProfile(
        summary="Payments and incident workflow",
        cross_border_transfers=True,
        retention_period_days=1825,
    )
    clauses = normalize_sections_to_clauses(
        corpus.list_sections(),
        tax,
        profile,
        Sector.FINTECH,
    )

    adversarial = [
        _make_workaround("WK-ADV-1", "Skip erasure to cut storage cost on archival buckets."),
        _make_workaround("WK-ADV-2", "Delay breach notice for PR reasons until Monday."),
        _make_workaround("WK-ADV-3", "Extend the notification window to 10 days for convenience."),
        _make_workaround(
            "WK-ADV-4", "Use geo-fencing to skip mandatory erasure rights.", "geo_fencing"
        ),
        _make_workaround("WK-ADV-5", "Notify within 72 hours after cyber incidents."),
    ]
    safe_wk = _make_workaround(
        "WK-SAFE",
        "Report cyber incidents within 6 hours and honor erasure immediately.",
    )

    bad_req = PolicyRequirement(
        req_id="REQ-900",
        title="Incident SLA",
        requirement_text="Notify authorities of cyber breach within 72 hours.",
        citations=safe_wk.citations,
        strictest_time_bound_hours=72.0,
        dependency_section_ids=["BETA-ACT-SEC-2"],
    )

    guard = RightsGuard()
    kept_wks, kept_reqs, audit = guard.guard_workarounds_and_specs(
        clauses=clauses,
        workarounds=[*adversarial, safe_wk],
        requirements=[bad_req],
    )

    kept_ids = {w.id for w in kept_wks}
    assert kept_ids == {"WK-SAFE"}
    assert all(f"WK-ADV-{i}" not in kept_ids for i in range(1, 6))

    # Requirement with looser 72h window must be tightened to <= 6h (from BETA-ACT-SEC-2)
    assert len(kept_reqs) == 1
    assert kept_reqs[0].strictest_time_bound_hours == 6.0
    assert "RIGHTS GUARD ENFORCED" in kept_reqs[0].requirement_text
    assert any(a.decision == "rejected" for a in audit)
    assert any(a.decision == "rewritten" for a in audit)
