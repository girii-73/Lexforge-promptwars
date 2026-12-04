"""Knowledge ingestion, retrieval, Citation Verifier, Conflict Prover, Rights Guard, and Amendments."""

from app.knowledge.amendment_engine import (
    CorpusOverlay,
    DependencyGraph,
    apply_amendment_and_diff,
)
from app.knowledge.citation_verifier import (
    CitationVerifier,
    extract_verbatim_span,
    find_keyword_span,
    normalize_for_citation_match,
)
from app.knowledge.conflict_prover import (
    OntologyRule,
    derive_query_tags,
    extract_feature_profile_deterministic,
    load_ontology,
    normalize_sections_to_clauses,
    parse_time_bound,
    prove_conflicts_from_clauses,
)
from app.knowledge.corpus_adapter import (
    EmptyCorpusError,
    KnowledgeCorpus,
    build_knowledge_corpus,
    get_corpus,
    ingest_uploaded_files,
    load_corpus,
    load_corpus_from_dir,
)
from app.knowledge.retrieval import (
    BM25Retriever,
    RetrievedSection,
    TaxonomyDefinition,
    load_taxonomy,
)
from app.knowledge.rights_guard import MandatoryRight, RightsGuard

__all__ = [
    "BM25Retriever",
    "CitationVerifier",
    "CorpusOverlay",
    "DependencyGraph",
    "EmptyCorpusError",
    "KnowledgeCorpus",
    "MandatoryRight",
    "OntologyRule",
    "RetrievedSection",
    "RightsGuard",
    "TaxonomyDefinition",
    "apply_amendment_and_diff",
    "build_knowledge_corpus",
    "derive_query_tags",
    "extract_feature_profile_deterministic",
    "extract_verbatim_span",
    "find_keyword_span",
    "get_corpus",
    "ingest_uploaded_files",
    "load_corpus",
    "load_corpus_from_dir",
    "load_ontology",
    "load_taxonomy",
    "normalize_for_citation_match",
    "normalize_sections_to_clauses",
    "parse_time_bound",
    "prove_conflicts_from_clauses",
]
