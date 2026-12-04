"""Download official regulatory texts over HTTP and compile the starter corpus.

NEVER hardcodes or paraphrases law text: all section texts are extracted
programmatically from downloaded official public sources. Any failed download
or missing section anchor is skipped and recorded in corpus/manifest.json.
"""

from __future__ import annotations

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from corpus_extractors import (
    extract_html_text,
    extract_pdf_text,
    normalize_verbatim,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
CORPUS_DIR = ROOT_DIR / "corpus"
MAX_SECTION_CHARS = 5000


@dataclass(frozen=True)
class SourceSpec:
    source_id: str
    jurisdiction: str
    jurisdiction_name: str
    instrument: str
    url: str
    fmt: str  # "eurlex_xhtml" | "ecfr_xml" | "pipeda_xml" | "ccpa_pdf" | "dpdp_pdf" | "certin_pdf" | "rbi_html" | "ico_html"
    attribution: str
    headers: dict[str, str]


SOURCES: list[SourceSpec] = [
    SourceSpec(
        source_id="EU-GDPR",
        jurisdiction="EU",
        jurisdiction_name="European Union",
        instrument="General Data Protection Regulation (Regulation (EU) 2016/679)",
        url="https://publications.europa.eu/resource/celex/32016R0679",
        fmt="eurlex_xhtml",
        attribution="EUR-Lex / Publications Office of the EU (Commission Decision 2011/833/EU)",
        headers={"Accept": "application/xhtml+xml", "Accept-Language": "en"},
    ),
    SourceSpec(
        source_id="EU-AMLD4",
        jurisdiction="EU",
        jurisdiction_name="European Union",
        instrument="Anti-Money Laundering Directive (Directive (EU) 2015/849)",
        url="https://publications.europa.eu/resource/celex/32015L0849",
        fmt="eurlex_xhtml",
        attribution="EUR-Lex / Publications Office of the EU (Commission Decision 2011/833/EU)",
        headers={"Accept": "application/xhtml+xml", "Accept-Language": "en"},
    ),
    SourceSpec(
        source_id="EU-AIACT",
        jurisdiction="EU",
        jurisdiction_name="European Union",
        instrument="EU Artificial Intelligence Act (Regulation (EU) 2024/1689)",
        url="https://publications.europa.eu/resource/celex/32024R1689",
        fmt="eurlex_xhtml",
        attribution="EUR-Lex / Publications Office of the EU (Commission Decision 2011/833/EU)",
        headers={"Accept": "application/xhtml+xml", "Accept-Language": "en"},
    ),
    SourceSpec(
        source_id="US-COPPA",
        jurisdiction="US",
        jurisdiction_name="United States (Federal & California)",
        instrument="Children's Online Privacy Protection Rule (16 CFR Part 312)",
        url="https://www.ecfr.gov/api/versioner/v1/full/2026-01-01/title-16.xml?part=312",
        fmt="ecfr_xml",
        attribution="U.S. Government Public Domain (17 U.S.C. 105) via eCFR API",
        headers={},
    ),
    SourceSpec(
        source_id="US-BSA",
        jurisdiction="US",
        jurisdiction_name="United States (Federal & California)",
        instrument="Bank Secrecy Act FinCEN Recordkeeping (31 CFR Part 1020)",
        url="https://www.ecfr.gov/api/versioner/v1/full/2026-01-01/title-31.xml?part=1020",
        fmt="ecfr_xml",
        attribution="U.S. Government Public Domain (17 U.S.C. 105) via eCFR API",
        headers={},
    ),
    SourceSpec(
        source_id="US-HIPAA",
        jurisdiction="US",
        jurisdiction_name="United States (Federal & California)",
        instrument="HIPAA Privacy, Security & Breach Rules (45 CFR Part 164)",
        url="https://www.ecfr.gov/api/versioner/v1/full/2026-01-01/title-45.xml?part=164",
        fmt="ecfr_xml",
        attribution="U.S. Government Public Domain (17 U.S.C. 105) via eCFR API",
        headers={},
    ),
    SourceSpec(
        source_id="US-FERPA",
        jurisdiction="US",
        jurisdiction_name="United States (Federal & California)",
        instrument="Family Educational Rights and Privacy Act (34 CFR Part 99)",
        url="https://www.ecfr.gov/api/versioner/v1/full/2026-01-01/title-34.xml?part=99",
        fmt="ecfr_xml",
        attribution="U.S. Government Public Domain (17 U.S.C. 105) via eCFR API",
        headers={},
    ),
    SourceSpec(
        source_id="US-CCPA",
        jurisdiction="US",
        jurisdiction_name="United States (Federal & California)",
        instrument="California Consumer Privacy Act (Cal. Civ. Code 1798.100 et seq.)",
        url="https://cppa.ca.gov/pdf/20260101_ccpa_statute.pdf",
        fmt="ccpa_pdf",
        attribution="California Privacy Protection Agency Official Public Statute PDF",
        headers={},
    ),
    SourceSpec(
        source_id="IN-DPDP",
        jurisdiction="IN",
        jurisdiction_name="India",
        instrument="Digital Personal Data Protection Act, 2023",
        url="https://www.indiacode.nic.in/bitstream/123456789/22037/1/a2023-22.pdf",
        fmt="dpdp_pdf",
        attribution="India Code (Ministry of Law and Justice, Government of India)",
        headers={},
    ),
    SourceSpec(
        source_id="IN-CERTIN",
        jurisdiction="IN",
        jurisdiction_name="India",
        instrument="CERT-In Cyber Security Directions (No. 20(3)/2022-CERT-In)",
        url="https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf",
        fmt="certin_pdf",
        attribution="CERT-In, Ministry of Electronics & IT, Government of India",
        headers={},
    ),
    SourceSpec(
        source_id="IN-RBI",
        jurisdiction="IN",
        jurisdiction_name="India",
        instrument="RBI Storage of Payment System Data Circular (DPSS.CO.OD No.2785/06.08.005/2017-2018)",
        url="https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=11244",
        fmt="rbi_html",
        attribution="Reserve Bank of India Official Public Circular",
        headers={},
    ),
    SourceSpec(
        source_id="CA-PIPEDA",
        jurisdiction="CA",
        jurisdiction_name="Canada",
        instrument="Personal Information Protection and Electronic Documents Act (S.C. 2000, c. 5)",
        url="https://laws-lois.justice.gc.ca/eng/XML/P-8.6.xml",
        fmt="pipeda_xml",
        attribution="Department of Justice Canada (Reproduction of Federal Law Order, SI/97-5)",
        headers={},
    ),
    SourceSpec(
        source_id="UK-ICO",
        jurisdiction="UK",
        jurisdiction_name="United Kingdom",
        instrument="UK ICO International Transfers Guidance (UK GDPR Chapter V)",
        url="https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/international-transfers/international-transfers-a-guide/",
        fmt="ico_html",
        attribution="UK Information Commissioner's Office (Open Government Licence v3.0)",
        headers={},
    ),
]


def _make_section_id(jurisdiction: str, source_id: str, section_number: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", section_number).strip("-").upper()
    return f"{source_id}-{slug}"


def _clip_clean(text: str, limit: int = MAX_SECTION_CHARS) -> str:
    norm = normalize_verbatim(text)
    if len(norm) <= limit:
        return norm
    # Clip at sentence boundary so text stays an exact prefix substring of the source.
    candidate = norm[:limit]
    last_dot = candidate.rfind(". ")
    if last_dot > limit // 2:
        return candidate[: last_dot + 1].strip()
    return candidate.strip()


def _extract_eurlex_articles(raw_xhtml: str, wanted: list[tuple[str, str]]) -> list[tuple[str, str]]:
    results: list[tuple[str, str]] = []
    for div_id, label in wanted:
        start_marker = f'id="{div_id}"'
        marker_idx = raw_xhtml.find(start_marker)
        if marker_idx == -1:
            continue
        idx = raw_xhtml.rfind("<div", 0, marker_idx)
        if idx == -1:
            continue
        # Scan forward until next top-level article div boundary
        next_match = re.search(
            r'<div[^>]+class="eli-subdivision"[^>]+id="art_',
            raw_xhtml[marker_idx + len(start_marker) :],
        )
        end = (
            marker_idx + len(start_marker) + next_match.start()
            if next_match
            else marker_idx + 25000
        )
        chunk_html = raw_xhtml[idx:end]
        plain = _clip_clean(extract_html_text(chunk_html))
        if plain:
            results.append((label, plain))
    return results


def _extract_ecfr_sections(raw_xml: str, wanted_nums: list[str]) -> list[tuple[str, str]]:
    root = ET.fromstring(raw_xml)
    wanted_set = set(wanted_nums)
    results: list[tuple[str, str]] = []
    for div8 in root.findall(".//DIV8"):
        num = div8.attrib.get("N", "").strip()
        if num in wanted_set:
            text = _clip_clean(" ".join(div8.itertext()))
            if text:
                results.append((f"Section {num}", text))
    return results


def _extract_pipeda_sections(raw_xml: str) -> list[tuple[str, str]]:
    root = ET.fromstring(raw_xml)
    results: list[tuple[str, str]] = []
    for sec in root.findall(".//Section"):
        lbl = (sec.findtext("Label") or "").strip()
        if lbl in {"10.1", "18"}:
            text = _clip_clean(" ".join(sec.itertext()))
            if text:
                results.append((f"Section {lbl}", text))
    for sched in root.findall(".//Schedule"):
        sched_text = normalize_verbatim(" ".join(sched.itertext()))
        for marker, next_marker, label in [
            ("4.1.3", "4.1.4", "Schedule 1 Clause 4.1.3"),
            ("4.3 Principle 3", "4.3.1", "Schedule 1 Clause 4.3"),
            ("4.5.3", "4.6", "Schedule 1 Clause 4.5.3"),
        ]:
            start = sched_text.find(marker)
            if start == -1:
                continue
            end = sched_text.find(next_marker, start + len(marker))
            snippet = sched_text[start:end] if end != -1 else sched_text[start : start + 1800]
            results.append((label, _clip_clean(snippet)))
        break
    return results


def _extract_ccpa_sections(raw_bytes: bytes) -> list[tuple[str, str]]:
    full = extract_pdf_text(raw_bytes)
    markers = [
        ("1798.105.", "1798.106.", "Section 1798.105"),
        ("1798.120.", "1798.121.", "Section 1798.120"),
        ("1798.155.", "1798.160.", "Section 1798.155"),
    ]
    results: list[tuple[str, str]] = []
    for start_tok, end_tok, label in markers:
        hits = [m.start() for m in re.finditer(re.escape(start_tok), full)]
        if len(hits) < 2:
            continue
        start = hits[1]
        end = full.find(end_tok, start + 50)
        snippet = full[start:end] if end != -1 else full[start : start + MAX_SECTION_CHARS]
        results.append((label, _clip_clean(snippet)))
    return results


def _extract_certin_sections(raw_bytes: bytes) -> list[tuple[str, str]]:
    full = extract_pdf_text(raw_bytes)
    results: list[tuple[str, str]] = []
    for start_tok, end_tok, label in [
        ("(ii) Any service provider", "(iii)", "Direction (ii)"),
        ("(iv) All service providers", "(v)", "Direction (iv)"),
    ]:
        start = full.find(start_tok)
        if start == -1:
            continue
        end = full.find(end_tok, start + 20)
        snippet = full[start:end] if end != -1 else full[start : start + 1800]
        results.append((label, _clip_clean(snippet)))
    return results


def _extract_rbi_sections(raw_html: str) -> list[tuple[str, str]]:
    full = extract_html_text(raw_html)
    results: list[tuple[str, str]] = []
    start = full.find("2. It is observed that not all payment")
    if start == -1:
        start = full.find("2. It is observed")
    if start != -1:
        end = full.find("4. ", start + 40)
        snippet = full[start:end] if end != -1 else full[start : start + 2200]
        results.append(("Paragraphs 2-3", _clip_clean(snippet)))
    return results


def _extract_dpdp_sections(raw_bytes: bytes) -> list[tuple[str, str]]:
    full = extract_pdf_text(raw_bytes)
    results: list[tuple[str, str]] = []
    for phrase, label in [
        ("9. (1)", "Section 9"),
        ("12. (1)", "Section 12"),
        ("16. (1)", "Section 16"),
        ("27. (1)", "Section 27"),
    ]:
        hits = [m.start() for m in re.finditer(re.escape(phrase), full)]
        if not hits:
            continue
        start = hits[-1]
        results.append((label, _clip_clean(full[start : start + 2200])))
    return results


def _extract_ico_sections(raw_html: str) -> list[tuple[str, str]]:
    full = extract_html_text(raw_html)
    idx = full.find("This brief guidance provides an overview")
    if idx == -1:
        idx = full.find("restricted transfer")
    if idx == -1:
        return []
    return [("International Transfers Guide", _clip_clean(full[idx : idx + 2200]))]


def _extract_for_source(spec: SourceSpec, raw_bytes: bytes, raw_text: str) -> list[tuple[str, str]]:
    if spec.source_id == "EU-GDPR":
        return _extract_eurlex_articles(
            raw_text,
            [
                ("art_8", "Article 8"),
                ("art_9", "Article 9"),
                ("art_17", "Article 17"),
                ("art_33", "Article 33"),
                ("art_44", "Article 44"),
                ("art_46", "Article 46"),
                ("art_58", "Article 58"),
            ],
        )
    if spec.source_id == "EU-AMLD4":
        return _extract_eurlex_articles(raw_text, [("art_40", "Article 40"), ("art_58", "Article 58")])
    if spec.source_id == "EU-AIACT":
        return _extract_eurlex_articles(raw_text, [("art_5", "Article 5"), ("art_50", "Article 50")])
    if spec.source_id == "US-COPPA":
        return _extract_ecfr_sections(raw_text, ["312.5", "312.10"])
    if spec.source_id == "US-BSA":
        return _extract_ecfr_sections(raw_text, ["1020.410"])
    if spec.source_id == "US-HIPAA":
        return _extract_ecfr_sections(raw_text, ["164.404", "164.530"])
    if spec.source_id == "US-FERPA":
        return _extract_ecfr_sections(raw_text, ["99.30", "99.31"])
    if spec.source_id == "US-CCPA":
        return _extract_ccpa_sections(raw_bytes)
    if spec.source_id == "IN-DPDP":
        return _extract_dpdp_sections(raw_bytes)
    if spec.source_id == "IN-CERTIN":
        return _extract_certin_sections(raw_bytes)
    if spec.source_id == "IN-RBI":
        return _extract_rbi_sections(raw_text)
    if spec.source_id == "CA-PIPEDA":
        return _extract_pipeda_sections(raw_text)
    if spec.source_id == "UK-ICO":
        return _extract_ico_sections(raw_text)
    return []


def build_starter_corpus(output_dir: Path = CORPUS_DIR) -> dict[str, Any]:
    """Fetch all official sources, extract verbatim sections, and write corpus/*.json."""
    output_dir.mkdir(parents=True, exist_ok=True)
    sections: list[dict[str, Any]] = []
    fetched_sources: list[dict[str, Any]] = []
    skipped_sources: list[dict[str, str]] = []
    now_iso = datetime.now(tz=UTC).isoformat()

    with httpx.Client(
        follow_redirects=True,
        timeout=35.0,
        headers={"User-Agent": "LexForge-CorpusBuilder/1.0"},
    ) as client:
        for spec in SOURCES:
            print(f"Fetching {spec.source_id} from {spec.url} ...")
            resp: httpx.Response | None = None
            last_err = ""
            for _attempt in range(2):
                try:
                    r = client.get(spec.url, headers=spec.headers)
                    if r.status_code == 200 and len(r.content) > 500:
                        resp = r
                        break
                    last_err = f"HTTP {r.status_code} ({len(r.content)} bytes)"
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {exc}"

            if resp is None:
                print(f"  SKIPPED {spec.source_id}: {last_err}")
                skipped_sources.append(
                    {"source_id": spec.source_id, "url": spec.url, "reason": last_err}
                )
                continue

            raw_bytes = resp.content
            sha256 = hashlib.sha256(raw_bytes).hexdigest()
            raw_text = resp.text if "pdf" not in spec.fmt else ""
            extracted = _extract_for_source(spec, raw_bytes, raw_text)
            if not extracted:
                print(f"  SKIPPED {spec.source_id}: no matching sections extracted")
                skipped_sources.append(
                    {
                        "source_id": spec.source_id,
                        "url": spec.url,
                        "reason": "Zero target sections extracted from downloaded document.",
                    }
                )
                continue

            seen_ids = {s["section_id"] for s in sections}
            added_count = 0
            for sec_num, verbatim in extracted:
                sec_id = _make_section_id(spec.jurisdiction, spec.source_id, sec_num)
                if sec_id in seen_ids:
                    continue
                seen_ids.add(sec_id)
                added_count += 1
                sections.append(
                    {
                        "section_id": sec_id,
                        "jurisdiction": spec.jurisdiction,
                        "jurisdiction_name": spec.jurisdiction_name,
                        "instrument": spec.instrument,
                        "section_number": sec_num,
                        "verbatim_text": verbatim,
                        "source_url": spec.url,
                        "source_format": spec.fmt,
                        "retrieved_at": now_iso,
                        "source_sha256": sha256,
                        "attribution": spec.attribution,
                        "synthetic": False,
                    }
                )
            fetched_sources.append(
                {
                    "source_id": spec.source_id,
                    "jurisdiction": spec.jurisdiction,
                    "instrument": spec.instrument,
                    "url": spec.url,
                    "attribution": spec.attribution,
                    "source_sha256": sha256,
                    "sections_extracted": added_count,
                }
            )
            print(f"  OK {spec.source_id}: extracted {added_count} section(s)")

    corpus_payload = {
        "corpus_source": "Team-compiled starter corpus (official public texts)",
        "generated_at": now_iso,
        "sections": sections,
    }
    manifest_payload = {
        "corpus_source": "Team-compiled starter corpus (official public texts)",
        "generated_at": now_iso,
        "total_sections": len(sections),
        "fetched_sources": fetched_sources,
        "skipped_sources": skipped_sources,
    }

    (output_dir / "starter_corpus.json").write_text(
        json.dumps(corpus_payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest_payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return manifest_payload


if __name__ == "__main__":
    summary = build_starter_corpus()
    print(json.dumps(summary, indent=2))
