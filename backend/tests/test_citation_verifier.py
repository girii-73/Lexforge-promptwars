"""Tests for deterministic Citation Verifier, fabricated-citation rejection, and substring invariants."""

from __future__ import annotations

import random
from pathlib import Path
from typing import TypeVar

import pytest
from app.agents.orchestrator import LexForgeOrchestrator
from app.config import Settings
from app.knowledge.citation_verifier import (
    CitationVerifier,
    normalize_for_citation_match,
)
from app.knowledge.corpus_adapter import load_corpus
from app.llm.base import LLMProvider, TokenBudgetTracker
from app.llm.cache import AnalysisLRUCache
from app.llm.mock_provider import MockProvider
from app.models.analysis import AgentClaimDraft, AnalysisRequest, FeatureProfile
from app.models.jurisdiction import Sector
from pydantic import BaseModel
from tests.conftest import build_synthetic_test_corpus

T = TypeVar("T", bound=BaseModel)


class _FabricatingProvider(LLMProvider):
    """Adversarial LLM provider returning fabricated section IDs and altered quotes."""

    mode = "gemini"

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        untrusted_data: str,
        context_data: str,
        response_model: type[T],
        budget: TokenBudgetTracker,
        timeout_seconds: float,
    ) -> T:
        _ = (system_prompt, untrusted_data, context_data, budget, timeout_seconds)
        if response_model is FeatureProfile:
            return response_model.model_validate(
                {
                    "summary": "Voice & payments feature",
                    "data_categories": ["financial_payment_records", "emotion_affect_inference"],
                    "cross_border_transfers": True,
                    "ai_use": True,
                    "retention_period_days": 1825,
                    "retention_label": "5 years",
                    "minimum_user_age": 13,
                    "feature_facts": ["Feature transfers records across borders for 5 years."],
                }
            )
        # Return a fabricated section_id AND an invented quote against a real section_id!
        return response_model.model_validate(
            {
                "claims": [
                    {
                        "claim_id": "FAKE-1",
                        "section_id": "INVENTED-STATUTE-999",
                        "char_start": 0,
                        "char_end": 50,
                        "claimed_quote": "Invented right to ignore everything.",
                    },
                    {
                        "claim_id": "ALTERED-2",
                        "section_id": "ALPHA-ACT-SEC-1",
                        "char_start": 0,
                        "char_end": 40,
                        "claimed_quote": "Completely fabricated text not in corpus.",
                    },
                ],
                "notes": "Injected fabricated claims.",
            }
        )


@pytest.mark.asyncio
async def test_fabricated_citations_are_rejected_end_to_end() -> None:
    corpus = build_synthetic_test_corpus()
    orchestrator = LexForgeOrchestrator(
        corpus=corpus,
        provider=_FabricatingProvider(),
        settings=Settings(),
        cache=AnalysisLRUCache(),
    )
    req = AnalysisRequest(
        feature_description="Fictional payment and emotion AI app for 13+ users across Alpha, Beta, Gamma.",
        jurisdictions=["ALPHA", "BETA", "GAMMA"],
        sector=Sector.FINTECH,
    )
    report = await orchestrator.analyze(req)

    rejected = [a for a in report.citation_audit if a.status == "rejected"]
    assert any(a.section_id == "INVENTED-STATUTE-999" for a in rejected)
    assert any(a.section_id == "ALPHA-ACT-SEC-1" for a in rejected)

    # Ensure zero fabricated IDs appear in displayed conflicts, matrix, workarounds, or specs
    displayed_ids = {c.section_id for m in report.matrix for c in [m.citation]} | {
        c.section_id for conf in report.conflicts for c in conf.citations
    }
    assert "INVENTED-STATUTE-999" not in displayed_ids


def test_citation_verifier_rejects_unretrieved_sections() -> None:
    corpus = build_synthetic_test_corpus()
    verifier = CitationVerifier()
    draft = AgentClaimDraft(
        claim_id="CLM-UNRETRIEVED",
        section_id="ALPHA-ACT-SEC-1",
        char_start=0,
        char_end=30,
    )
    # Retrieval log only contains BETA-ACT-SEC-1, NOT ALPHA-ACT-SEC-1
    verified, audit = verifier.verify_agent_claims([draft], corpus, {"BETA-ACT-SEC-1"})
    assert verified == []
    assert audit[0].status == "rejected"
    assert "not retrieved" in audit[0].reason.lower()


@pytest.mark.asyncio
async def test_property_every_displayed_quote_is_exact_corpus_substring() -> None:
    """Property check over randomized feature combinations & real starter corpus."""
    corpus = load_corpus()
    orchestrator = LexForgeOrchestrator(
        corpus=corpus,
        provider=MockProvider(),
        settings=Settings(),
        cache=AnalysisLRUCache(),
    )
    all_jurs = list(corpus.jurisdictions.keys())
    rng = random.Random(42)  # noqa: S311

    for trial in range(5):
        chosen = rng.sample(all_jurs, k=min(len(all_jurs), rng.randint(2, len(all_jurs))))
        req = AnalysisRequest(
            feature_description=corpus.presets[0].feature_description,
            jurisdictions=chosen,
            sector=list(Sector)[trial % len(Sector)],
        )
        report = await orchestrator.analyze(req)
        retrieved_ids = {sid for r in report.retrieval_log for sid in r.section_ids_returned}

        all_refs = [
            *[m.citation for m in report.matrix],
            *[c for conf in report.conflicts for c in conf.citations],
            *[c for wk in report.workarounds for c in wk.citations],
            *[c for req_item in report.policy_requirements for c in req_item.citations],
        ]
        for ref in all_refs:
            assert ref.section_id in corpus.sections_by_id
            assert ref.section_id in retrieved_ids
            sec_text = normalize_for_citation_match(
                corpus.sections_by_id[ref.section_id].verbatim_text
            )
            quote_text = normalize_for_citation_match(ref.verbatim_quote)
            assert quote_text
            assert quote_text in sec_text

        for conf in report.conflicts:
            for prem in conf.proof.premises:
                if prem.kind == "verbatim_clause":
                    assert prem.section_id in corpus.sections_by_id
                    assert prem.verbatim_quote
                    assert normalize_for_citation_match(
                        prem.verbatim_quote
                    ) in normalize_for_citation_match(
                        corpus.sections_by_id[prem.section_id].verbatim_text
                    )


@pytest.mark.asyncio
async def test_empty_retrieval_outputs_no_provision_found() -> None:
    corpus = build_synthetic_test_corpus()
    # Query a jurisdiction not in corpus via direct analyst on a corpus missing 'DELTA'
    from app.agents.base import AgentContext
    from app.agents.jurisdiction_analyst import JurisdictionAnalystAgent, JurisdictionAnalystInput
    from app.knowledge.conflict_prover import load_ontology
    from app.knowledge.retrieval import BM25Retriever, load_taxonomy
    from app.llm.mock_provider import MockProvider
    from app.models.jurisdiction import JurisdictionConfig

    cfg = Settings()
    tax = load_taxonomy(cfg.taxonomy_path)
    ont = load_ontology(cfg.ontology_path)
    ctx = AgentContext(
        corpus=corpus,
        retriever=BM25Retriever(corpus.list_sections(), tax),
        taxonomy=tax,
        ontology=ont,
        provider=MockProvider(),
        budget=TokenBudgetTracker(5000),
        timeout_seconds=5.0,
    )
    out = await JurisdictionAnalystAgent().run(
        JurisdictionAnalystInput(
            jurisdiction=JurisdictionConfig(code="DELTA", name="Delta"),
            feature_profile=FeatureProfile(summary="Test feature"),
            sector=Sector.GENERAL,
        ),
        ctx,
    )
    assert out.empty_notice == "no provision found in the provided corpus"
    _ = Path
