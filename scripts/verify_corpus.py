"""Re-fetch official source URLs and verify every stored corpus section matches verbatim."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import httpx

from corpus_extractors import (
    extract_html_text,
    extract_pdf_text,
    extract_xml_text,
    normalize_verbatim,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CORPUS_DIR = ROOT_DIR / "corpus"


def _extract_full_text(source_format: str, resp: httpx.Response) -> str:
    if "pdf" in source_format:
        return extract_pdf_text(resp.content)
    if "xml" in source_format and "xhtml" not in source_format:
        return extract_xml_text(resp.text)
    return extract_html_text(resp.text)


def verify_corpus_dir(
    corpus_dir: Path = DEFAULT_CORPUS_DIR,
    *,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Re-fetch each unique source_url and confirm every section appears verbatim."""
    corpus_file = corpus_dir / "starter_corpus.json"
    if not corpus_file.exists():
        raise FileNotFoundError(f"Starter corpus file not found: {corpus_file}")

    payload = json.loads(corpus_file.read_text(encoding="utf-8"))
    sections = payload.get("sections", [])
    if not sections:
        raise ValueError("Starter corpus contains zero sections.")

    by_url: dict[str, list[dict[str, Any]]] = {}
    for sec in sections:
        by_url.setdefault(sec["source_url"], []).append(sec)

    verified_count = 0
    failed_sections: list[dict[str, str]] = []
    unreachable_urls: list[dict[str, str]] = []

    with httpx.Client(
        follow_redirects=True,
        timeout=35.0,
        headers={"User-Agent": "LexForge-CorpusVerifier/1.0"},
        transport=transport,
    ) as client:
        for url, url_sections in by_url.items():
            fmt = str(url_sections[0].get("source_format", "html"))
            extra_headers: dict[str, str] = {}
            if "xhtml" in fmt:
                extra_headers = {"Accept": "application/xhtml+xml", "Accept-Language": "en"}

            try:
                resp = client.get(url, headers=extra_headers)
                if resp.status_code != 200:
                    unreachable_urls.append({"url": url, "reason": f"HTTP {resp.status_code}"})
                    continue
                live_text = _extract_full_text(fmt, resp)
            except Exception as exc:
                unreachable_urls.append({"url": url, "reason": f"{type(exc).__name__}: {exc}"})
                continue

            for sec in url_sections:
                expected = normalize_verbatim(sec["verbatim_text"])
                if expected and expected in live_text:
                    verified_count += 1
                else:
                    failed_sections.append(
                        {
                            "section_id": sec["section_id"],
                            "url": url,
                            "reason": "Stored verbatim_text not found as exact substring in live source.",
                        }
                    )

    return {
        "total_sections": len(sections),
        "verified_count": verified_count,
        "failed_sections": failed_sections,
        "unreachable_urls": unreachable_urls,
        "passed": len(failed_sections) == 0 and len(unreachable_urls) == 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify starter corpus against official URLs.")
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument(
        "--allow-unreachable",
        action="store_true",
        help="Fail only on text mismatch, not transient remote timeouts.",
    )
    args = parser.parse_args()

    result = verify_corpus_dir(args.corpus_dir)
    print(json.dumps(result, indent=2))
    if result["failed_sections"]:
        return 1
    if result["unreachable_urls"] and not args.allow_unreachable:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
