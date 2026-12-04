"""In-memory thread/async-safe LRU cache keyed by normalized inputs + corpus fingerprint."""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from threading import Lock

from app.models.analysis import AnalysisReport
from app.models.jurisdiction import Sector


def compute_cache_key(
    feature_description: str,
    jurisdictions: list[str],
    sector: Sector,
    provider_mode: str,
    corpus_fingerprint: str = "default",
) -> str:
    """Compute a deterministic SHA-256 cache key scoped to inputs and active corpus."""
    normalized_feature = " ".join(feature_description.split())
    payload = {
        "feature": normalized_feature,
        "jurisdictions": sorted({j.strip().upper() for j in jurisdictions}),
        "sector": sector.value,
        "provider_mode": provider_mode,
        "corpus_fingerprint": corpus_fingerprint,
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class AnalysisLRUCache:
    """Bounded in-memory LRU cache for completed analysis reports."""

    def __init__(self, max_size: int = 128) -> None:
        self._max_size = max(1, max_size)
        self._store: OrderedDict[str, AnalysisReport] = OrderedDict()
        self._lock = Lock()

    def get(self, key: str) -> AnalysisReport | None:
        """Retrieve a cached report and mark it recently used."""
        with self._lock:
            report = self._store.get(key)
            if report is None:
                return None
            self._store.move_to_end(key)
            return report.model_copy(deep=True, update={"cache_hit": True})

    def put(self, key: str, report: AnalysisReport) -> None:
        """Insert or update a report in the bounded LRU cache."""
        with self._lock:
            self._store[key] = report.model_copy(deep=True, update={"cache_hit": False})
            self._store.move_to_end(key)
            while len(self._store) > self._max_size:
                self._store.popitem(last=False)

    def clear(self) -> None:
        """Evict all cached entries."""
        with self._lock:
            self._store.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)
