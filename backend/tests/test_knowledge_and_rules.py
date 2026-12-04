"""Tests for config-driven knowledge corpus, tag+BM25 retrieval, and deterministic rules."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from app.config import Settings
from app.knowledge.loader import load_corpus
from app.knowledge.retrieval import BM25Retriever
from app.knowledge.rules_engine import (
    evaluate_conflict_rules,
    extract_feature_profile_deterministic,
)
from app.models.analysis import ConflictType
from app.models.jurisdiction import Sector


def test_load_default_corpus_has_all_seed_jurisdictions() -> None:
    corpus = load_corpus()
    assert set(corpus.jurisdictions.keys()) == {"EU", "US", "IN", "UK", "CN"}
    assert len(corpus.provisions_by_id) >= 25
    assert len(corpus.presets) == 3
    demo = corpus.presets[0]
    assert demo.jurisdictions == ["EU", "US", "IN", "UK", "CN"]
    assert "emotion" in demo.feature_description.lower()


def test_adding_jurisdiction_is_config_only_change(tmp_path: Path) -> None:
    reg_dir = tmp_path / "regulations"
    reg_dir.mkdir()
    jurisdictions_path = tmp_path / "jurisdictions.json"
    presets_path = tmp_path / "presets.json"

    jurisdictions_path.write_text(
        json.dumps(
            [
                {
                    "code": "BR",
                    "name": "Brazil",
                    "region": "South America",
                    "regulator": "ANPD",
                    "data_file": "br.json",
                    "default_enabled": True,
                }
            ]
        ),
        encoding="utf-8",
    )
    (reg_dir / "br.json").write_text(
        json.dumps(
            [
                {
                    "id": "BR-LGPD-ART18",
                    "jurisdiction": "BR",
                    "instrument": "LGPD (Law No. 13.709/2018)",
                    "article_section": "Article 18",
                    "topic_tags": ["erasure", "deletion"],
                    "paraphrased_obligation": "Data subjects may request deletion of personal data processed with consent.",
                    "applicability_conditions": ["personal_data_retention"],
                    "source_url": "https://www.planalto.gov.br/",
                    "last_verified": "2026-12-04",
                    "verified": False,
                }
            ]
        ),
        encoding="utf-8",
    )
    presets_path.write_text("[]", encoding="utf-8")

    cfg = Settings(
        jurisdictions_config_path=jurisdictions_path,
        regulations_dir=reg_dir,
        presets_path=presets_path,
    )
    corpus = load_corpus(cfg)
    assert "BR" in corpus.jurisdictions
    assert "BR-LGPD-ART18" in corpus.provisions_by_id


def test_bm25_retriever_scopes_by_jurisdiction_and_tags() -> None:
    corpus = load_corpus()
    retriever = BM25Retriever(corpus.list_provisions())
    results = retriever.retrieve(
        "emotion recognition voice recording children 13",
        jurisdiction="EU",
        tags={"emotion_recognition", "children"},
        sector="ai",
        top_k=4,
    )
    assert len(results) == 4
    assert all(item.provision.jurisdiction == "EU" for item in results)
    ids = {item.provision.id for item in results}
    assert "EU-AIACT-ART5" in ids or "EU-AIACT-ART50" in ids


def test_rules_engine_detects_all_five_seed_conflict_patterns() -> None:
    corpus = load_corpus()
    demo_text = (
        "AI-powered customer support assistant that records voice calls, detects customer emotion, "
        "stores transcripts for 5 years, shares data with a US analytics vendor, and is available "
        "to users aged 13+ in the EU, California, India, UK, and China."
    )
    profile = extract_feature_profile_deterministic(demo_text, Sector.AI)
    assert profile.ai_use is True
    assert "emotion_recognition" in profile.ai_capabilities
    assert profile.retention_period_days == 1825
    assert profile.minimum_user_age == 13
    assert profile.cross_border_transfers is True
    assert "US" in profile.transfer_destinations

    conflicts = evaluate_conflict_rules(
        profile,
        ["EU", "US", "IN", "UK", "CN"],
        Sector.AI,
        corpus,
    )
    rule_ids = {c.rule_id for c in conflicts}
    assert rule_ids == {
        "RULE-ERASURE-VS-RETENTION",
        "RULE-BREACH-WINDOWS",
        "RULE-LOCALIZATION-VS-TRANSFER",
        "RULE-AGE-OF-CONSENT",
        "RULE-AI-EMOTION-RESTRICTIONS",
    }


def test_fintech_aml_retention_creates_direct_contradiction() -> None:
    corpus = load_corpus()
    text = (
        "Digital KYC payments wallet for users aged 18+ that retains AML verification records "
        "and voice support logs for 5 years and shares analytics with a US vendor."
    )
    profile = extract_feature_profile_deterministic(text, Sector.FINTECH)
    conflicts = evaluate_conflict_rules(profile, ["EU", "US", "IN"], Sector.FINTECH, corpus)
    erasure_conflict = next(c for c in conflicts if c.rule_id == "RULE-ERASURE-VS-RETENTION")
    assert erasure_conflict.conflict_type == ConflictType.DIRECT_CONTRADICTION
    cited_ids = {c.provision_id for c in erasure_conflict.citations}
    assert "EU-AMLD4-ART40" in cited_ids
    assert "US-BSA-1020-410" in cited_ids


def test_validate_jurisdictions_rejects_unknown_code() -> None:
    corpus = load_corpus()
    with pytest.raises(ValueError, match="Unsupported jurisdiction"):
        corpus.validate_jurisdictions(["EU", "MARS"])
