"""Deterministic hybrid tag-filter and BM25 retriever (no vector DB)."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from app.models.regulation import RegulationProvision

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def tokenize(text: str) -> list[str]:
    """Normalize and tokenize text into lowercase alphanumeric/underscore tokens."""
    return _TOKEN_RE.findall(text.lower())


@dataclass(frozen=True)
class RetrievedProvision:
    """Scored regulatory provision returned by hybrid tag + BM25 search."""

    provision: RegulationProvision
    score: float
    matched_tags: list[str]


class BM25Retriever:
    """Pure-Python Okapi BM25 retriever enhanced with tag and sector filters."""

    def __init__(
        self,
        provisions: list[RegulationProvision],
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self._provisions = provisions
        self._k1 = k1
        self._b = b
        self._doc_tokens: list[list[str]] = []
        self._doc_tfs: list[Counter[str]] = []
        self._doc_freq: Counter[str] = Counter()

        for prov in provisions:
            combined = " ".join(
                [
                    prov.instrument,
                    prov.article_section,
                    " ".join(prov.topic_tags),
                    " ".join(prov.applicability_conditions),
                    prov.paraphrased_obligation,
                ]
            )
            tokens = tokenize(combined)
            self._doc_tokens.append(tokens)
            tf = Counter(tokens)
            self._doc_tfs.append(tf)
            for term in tf:
                self._doc_freq[term] += 1

        total_docs = len(provisions)
        self._avg_dl = sum(len(doc) for doc in self._doc_tokens) / total_docs if total_docs else 1.0
        self._total_docs = total_docs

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
        sector: str | None = None,
        top_k: int = 6,
    ) -> list[RetrievedProvision]:
        """Rank provisions scoped by optional jurisdiction, tags, and sector."""
        query_tokens = tokenize(query_text)
        desired_tags = {t.lower() for t in (tags or set())}
        target_jurisdiction = jurisdiction.upper() if jurisdiction else None
        target_sector = sector.lower() if sector else None

        scored: list[RetrievedProvision] = []
        for idx, prov in enumerate(self._provisions):
            if target_jurisdiction and prov.jurisdiction.upper() != target_jurisdiction:
                continue

            prov_tags = {t.lower() for t in prov.topic_tags}
            matched = sorted(prov_tags & desired_tags) if desired_tags else []

            bm25 = self._bm25_score(query_tokens, idx)
            tag_bonus = len(matched) * 2.5
            sector_bonus = (
                1.75
                if target_sector and target_sector in {s.lower() for s in prov.sector_overlays}
                else 0.0
            )
            total = bm25 + tag_bonus + sector_bonus

            # Include scoped jurisdiction items even if sparse lexical match, ordered by relevance.
            if total > 0.0 or target_jurisdiction is not None:
                scored.append(
                    RetrievedProvision(
                        provision=prov,
                        score=round(total, 4),
                        matched_tags=matched,
                    )
                )

        scored.sort(key=lambda item: (-item.score, item.provision.id))
        return scored[:top_k]
