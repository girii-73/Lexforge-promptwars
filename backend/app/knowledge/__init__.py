"""Knowledge base loader, hybrid tag+BM25 retriever, and deterministic conflict rules engine."""

from app.knowledge.loader import KnowledgeCorpus, load_corpus
from app.knowledge.retrieval import BM25Retriever, RetrievedProvision
from app.knowledge.rules_engine import (
    evaluate_conflict_rules,
    extract_feature_profile_deterministic,
)

__all__ = [
    "BM25Retriever",
    "KnowledgeCorpus",
    "RetrievedProvision",
    "evaluate_conflict_rules",
    "extract_feature_profile_deterministic",
    "load_corpus",
]
