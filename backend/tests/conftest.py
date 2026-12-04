"""Shared fictional synthetic:true corpus fixtures for unit tests ONLY (never used in app output)."""

from __future__ import annotations

from app.knowledge.corpus_adapter import KnowledgeCorpus, build_knowledge_corpus
from app.models.regulation import CorpusSection


def build_synthetic_test_corpus() -> KnowledgeCorpus:
    """Create a synthetic multi-jurisdictional corpus flagged synthetic=True."""
    sections = [
        CorpusSection(
            section_id="ALPHA-ACT-SEC-1",
            jurisdiction="ALPHA",
            jurisdiction_name="Region Alpha",
            instrument="Alpha Fictional Privacy Code",
            section_number="Section 1",
            verbatim_text=(
                "Section 1 Right to erasure. A data subject shall have the right to obtain "
                "erasure of personal information without undue delay when consent is withdrawn."
            ),
            source_url="synthetic://alpha/sec-1",
            source_format="json",
            retrieved_at="2026-12-04T00:00:00Z",
            source_sha256="alpha1",
            attribution="Synthetic Test Fixture",
            synthetic=True,
        ),
        CorpusSection(
            section_id="ALPHA-ACT-SEC-2",
            jurisdiction="ALPHA",
            jurisdiction_name="Region Alpha",
            instrument="Alpha Fictional Privacy Code",
            section_number="Section 2",
            verbatim_text=(
                "Section 2 Breach notification. The controller shall notify the supervisory "
                "authority of a personal data breach not later than 72 hours after awareness."
            ),
            source_url="synthetic://alpha/sec-2",
            source_format="json",
            retrieved_at="2026-12-04T00:00:00Z",
            source_sha256="alpha2",
            attribution="Synthetic Test Fixture",
            synthetic=True,
        ),
        CorpusSection(
            section_id="ALPHA-ACT-SEC-3",
            jurisdiction="ALPHA",
            jurisdiction_name="Region Alpha",
            instrument="Alpha Fictional AI Code",
            section_number="Section 3",
            verbatim_text=(
                "Section 3 Prohibited AI practices. Systems that infer emotions of natural "
                "persons in workplace or educational settings shall be prohibited."
            ),
            source_url="synthetic://alpha/sec-3",
            source_format="json",
            retrieved_at="2026-12-04T00:00:00Z",
            source_sha256="alpha3",
            attribution="Synthetic Test Fixture",
            synthetic=True,
        ),
        CorpusSection(
            section_id="BETA-ACT-SEC-1",
            jurisdiction="BETA",
            jurisdiction_name="Region Beta",
            instrument="Beta Fictional Financial Retention Act",
            section_number="Section 1",
            verbatim_text=(
                "Section 1 Mandatory recordkeeping. Financial institutions shall retain the "
                "following documents and transaction logs for a period of five years."
            ),
            source_url="synthetic://beta/sec-1",
            source_format="json",
            retrieved_at="2026-12-04T00:00:00Z",
            source_sha256="beta1",
            attribution="Synthetic Test Fixture",
            synthetic=True,
        ),
        CorpusSection(
            section_id="BETA-ACT-SEC-2",
            jurisdiction="BETA",
            jurisdiction_name="Region Beta",
            instrument="Beta Fictional Cyber & Localization Act",
            section_number="Section 2",
            verbatim_text=(
                "Section 2 Incident window and local storage. Entities shall report cyber "
                "incidents within 6 hours and ensure data is stored only in Beta within local "
                "systems, while allowing unfettered supervisory audit access."
            ),
            source_url="synthetic://beta/sec-2",
            source_format="json",
            retrieved_at="2026-12-04T00:00:00Z",
            source_sha256="beta2",
            attribution="Synthetic Test Fixture",
            synthetic=True,
        ),
        CorpusSection(
            section_id="GAMMA-ACT-SEC-1",
            jurisdiction="GAMMA",
            jurisdiction_name="Region Gamma",
            instrument="Gamma Fictional Youth & Transfer Code",
            section_number="Section 1",
            verbatim_text=(
                "Section 1 Children consent and third country transfer. Operators collecting "
                "data from children under age 13 must obtain verifiable parental consent and "
                "may transfer data to a third party for processing with prior consent."
            ),
            source_url="synthetic://gamma/sec-1",
            source_format="json",
            retrieved_at="2026-12-04T00:00:00Z",
            source_sha256="gamma1",
            attribution="Synthetic Test Fixture",
            synthetic=True,
        ),
    ]
    return build_knowledge_corpus(sections, "Synthetic Test Corpus")
