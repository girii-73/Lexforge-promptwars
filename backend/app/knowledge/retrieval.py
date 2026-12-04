"""Deterministic taxonomy tagging, BM25 top-k retrieval, and per-run retrieval logging."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from app.models.analysis import RetrievalLogEntry
from app.models.regulation import CorpusSection

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


class ObligationTaxonomyRule(TypedDict):
    """Typed taxonomy obligation entry loaded from taxonomy.json."""

    label: str
    keywords: list[str]
    action: str
    default_modality: str


def tokenize(text: str) -> list[str]:
    """Normalize and tokenize text into lowercase alphanumeric tokens."""
    return _TOKEN_RE.findall(text.lower())


@dataclass(frozen=True)
class TaxonomyDefinition:
    """Loaded obligation taxonomy mapping obligation types to keyword patterns."""

    obligations: dict[str, ObligationTaxonomyRule]

    def tag_text(self, text: str) -> list[str]:
        """Return matching obligation tags for a statutory text block."""
        lower = text.lower()
        tags: list[str] = []
        for tag, meta in self.obligations.items():
            keywords = meta["keywords"]
            if any(kw.lower() in lower for kw in keywords):
                tags.append(tag)
        return tags


def load_taxonomy(path: Path) -> TaxonomyDefinition:
    """Load backend/data/taxonomy.json."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    parsed: dict[str, ObligationTaxonomyRule] = {}
    for key, val in raw.get("obligations", {}).items():
        parsed[str(key)] = ObligationTaxonomyRule(
            label=str(val.get("label", key)),
            keywords=[str(k) for k in val.get("keywords", [])],
            action=str(val.get("action", key)),
            default_modality=str(val.get("default_modality", "MUST")),
        )
    return TaxonomyDefinition(obligations=parsed)


@dataclass(frozen=True)
class RetrievedSection:
    """Scored corpus section returned by taxonomy + BM25 search."""

    section: CorpusSection
    score: float
    matched_tags: list[str]
    all_tags: list[str]


class BM25Retriever:
    """Pure-Python Okapi BM25 retriever combined with taxonomy tag filtering & logging."""

    def __init__(
        self,
        sections: list[CorpusSection],
        taxonomy: TaxonomyDefinition,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self._sections = sections
        self._taxonomy = taxonomy
        self._k1 = k1
        self._b = b
        self._section_tags: list[list[str]] = []
        self._doc_tokens: list[list[str]] = []
        self._doc_tfs: list[Counter[str]] = []
        self._doc_freq: Counter[str] = Counter()

        for sec in sections:
            tags = taxonomy.tag_text(sec.verbatim_text)
            self._section_tags.append(tags)
            combined = " ".join(
                [sec.instrument, sec.section_number, " ".join(tags), sec.verbatim_text]
            )
            tokens = tokenize(combined)
            self._doc_tokens.append(tokens)
            tf = Counter(tokens)
            self._doc_tfs.append(tf)
            for term in tf:
                self._doc_freq[term] += 1

        total = len(sections)
        self._total_docs = total
        self._avg_dl = sum(len(doc) for doc in self._doc_tokens) / total if total else 1.0

    def _bm25_score(self, query_tokens: list[str], doc_idx: int) -> float:
        if not query_tokens or self._total_docs == 0:
            return 0.0
        tf_map = self._doc_tfs[doc_idx]
        doc_len = len(self._doc_tokens[doc_idx])
        score = 0.0
        for term in query_tokens:
            tf = tf_map.get(term, 0)
            if tf == 0:
                continue
            df = self._doc_freq.get(term, 0)
            idf = math.log(1.0 + (self._total_docs - df + 0.5) / (df + 0.5))
            denom = tf + self._k1 * (1.0 - self._b + self._b * (doc_len / self._avg_dl))
            score += idf * ((tf * (self._k1 + 1.0)) / denom)
        return score

    def retrieve(
        self,
        query_text: str,
        *,
        jurisdiction: str | None = None,
        tags: set[str] | None = None,
        top_k: int = 8,
        retrieval_log: list[RetrievalLogEntry] | None = None,
    ) -> list[RetrievedSection]:
        """Rank sections scoped by jurisdiction and tags, appending to retrieval_log."""
        query_tokens = tokenize(query_text)
        desired_tags = {t.lower() for t in (tags or set())}
        target_j = jurisdiction.upper() if jurisdiction else None

        scored: list[RetrievedSection] = []
        for idx, sec in enumerate(self._sections):
            if target_j and sec.jurisdiction.upper() != target_j:
                continue
            sec_tags = self._section_tags[idx]
            matched = sorted(set(sec_tags) & desired_tags) if desired_tags else []
            bm25 = self._bm25_score(query_tokens, idx)
            tag_bonus = len(matched) * 2.5
            total = bm25 + tag_bonus
            if total > 0.0 or target_j is not None:
                scored.append(
                    RetrievedSection(
                        section=sec,
                        score=round(total, 4),
                        matched_tags=matched,
                        all_tags=sec_tags,
                    )
                )

        scored.sort(key=lambda item: (-item.score, item.section.section_id))
        top_results = scored[:top_k]

        if retrieval_log is not None:
            retrieval_log.append(
                RetrievalLogEntry(
                    query=query_text[:200],
                    jurisdiction=target_j,
                    section_ids_returned=[r.section.section_id for r in top_results],
                )
            )

        return top_results
