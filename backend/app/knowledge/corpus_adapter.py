"""Corpus-agnostic ingestion adapter supporting .json, .md, .txt, .html, and .pdf."""

from __future__ import annotations

import hashlib
import io
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from app.config import Settings, get_settings
from app.models.jurisdiction import (
    AmendmentPreset,
    CorpusAttribution,
    JurisdictionConfig,
    PresetScenario,
    Sector,
)
from app.models.regulation import CorpusSection

_SECTION_SPLIT_RE = re.compile(
    r"(?=^(?:#{1,3}\s+|(?:Article|Section|Clause|Direction|Paragraph|Rule|§)\s+[A-Za-z0-9.\-()]+))",
    re.MULTILINE,
)
_TAG_STRIP_RE = re.compile(r"\s+")


class EmptyCorpusError(RuntimeError):
    """Raised loudly when CORPUS_DIR is missing or yields zero sections."""


def normalize_text(text: str) -> str:
    """Normalize Unicode to NFC and collapse consecutive whitespace."""
    return _TAG_STRIP_RE.sub(" ", unicodedata.normalize("NFC", text)).strip()


class _HtmlSectionExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        _ = attrs
        if tag in ("script", "style", "noscript"):
            self._skip += 1
        elif tag in ("h1", "h2", "h3", "section", "article"):
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript") and self._skip > 0:
            self._skip -= 1
        elif tag in ("p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "section", "article"):
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip == 0:
            self._parts.append(data)

    def extracted(self) -> str:
        return "".join(self._parts)


def _stable_section_id(jurisdiction: str, instrument: str, section_number: str) -> str:
    j_slug = re.sub(r"[^A-Za-z0-9]+", "", jurisdiction.upper()) or "GEN"
    inst_slug = re.sub(r"[^A-Za-z0-9]+", "-", instrument.upper()).strip("-")[:24] or "DOC"
    sec_slug = re.sub(r"[^A-Za-z0-9]+", "-", section_number.upper()).strip("-")[:24] or "SEC"
    return f"{j_slug}-{inst_slug}-{sec_slug}"


def _split_plain_into_sections(
    *,
    raw_text: str,
    filename: str,
    source_format: str,
    raw_bytes: bytes,
    corpus_source: str,
) -> list[CorpusSection]:
    stem = Path(filename).stem
    jurisdiction = stem.split("_")[0].split("-")[0].upper()
    if len(jurisdiction) < 2 or len(jurisdiction) > 6 or not jurisdiction.isalpha():
        jurisdiction = "CUSTOM"
    instrument = stem.replace("_", " ").replace("-", " ").title() or "Uploaded Instrument"
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    now_iso = datetime.now(tz=UTC).isoformat()

    chunks = [chunk.strip() for chunk in _SECTION_SPLIT_RE.split(raw_text) if chunk.strip()]
    if not chunks and raw_text.strip():
        chunks = [raw_text.strip()]

    sections: list[CorpusSection] = []
    for idx, chunk in enumerate(chunks, start=1):
        first_line = (
            chunk.splitlines()[0].lstrip("#").strip() if chunk.splitlines() else f"Section {idx}"
        )
        sec_num = first_line[:60] if first_line else f"Section {idx}"
        sec_id = _stable_section_id(jurisdiction, stem, f"{idx}-{sec_num[:16]}")
        sections.append(
            CorpusSection(
                section_id=sec_id,
                jurisdiction=jurisdiction,
                jurisdiction_name=jurisdiction,
                instrument=instrument,
                section_number=sec_num,
                verbatim_text=chunk,
                source_url=f"uploaded://{filename}",
                source_format=source_format,
                retrieved_at=now_iso,
                source_sha256=sha256,
                attribution=corpus_source,
                synthetic=False,
            )
        )
    return sections


def parse_corpus_bytes(
    *,
    filename: str,
    raw_bytes: bytes,
    corpus_source: str,
    allow_synthetic: bool = False,
) -> tuple[list[CorpusSection], str | None]:
    """Parse .json, .md, .txt, .html, or text-based .pdf into unmodified CorpusSection items."""
    ext = Path(filename).suffix.lower()
    if ext == ".json":
        data: Any = json.loads(raw_bytes.decode("utf-8"))
        detected_source: str | None = None
        if isinstance(data, dict):
            detected_source = data.get("corpus_source")
            raw_list = data.get("sections", [])
        elif isinstance(data, list):
            raw_list = data
        else:
            raise ValueError(f"Unsupported JSON root structure in {filename}.")

        sections: list[CorpusSection] = []
        for idx, item in enumerate(raw_list, start=1):
            if not isinstance(item, dict):
                continue
            is_synthetic = bool(item.get("synthetic", False))
            if is_synthetic and not allow_synthetic:
                raise ValueError(
                    f"Synthetic test fixture section found in {filename}; forbidden in app output."
                )
            text = str(item.get("verbatim_text") or item.get("text") or item.get("content") or "")
            if not text.strip():
                continue
            jurisdiction = str(item.get("jurisdiction", "CUSTOM")).strip().upper()
            instrument = str(item.get("instrument") or Path(filename).stem).strip()
            section_num = str(item.get("section_number") or f"Section {idx}").strip()
            sec_id = str(
                item.get("section_id") or _stable_section_id(jurisdiction, instrument, section_num)
            ).strip()
            sections.append(
                CorpusSection(
                    section_id=sec_id,
                    jurisdiction=jurisdiction,
                    jurisdiction_name=str(item.get("jurisdiction_name") or jurisdiction),
                    instrument=instrument,
                    section_number=section_num,
                    verbatim_text=text,
                    source_url=str(item.get("source_url") or f"uploaded://{filename}"),
                    source_format=str(item.get("source_format") or "json"),
                    retrieved_at=str(item.get("retrieved_at") or ""),
                    source_sha256=str(item.get("source_sha256") or ""),
                    attribution=str(item.get("attribution") or corpus_source),
                    synthetic=is_synthetic,
                )
            )
        return sections, detected_source

    if ext in {".md", ".txt"}:
        decoded = raw_bytes.decode("utf-8")
        return (
            _split_plain_into_sections(
                raw_text=decoded,
                filename=filename,
                source_format=ext.lstrip("."),
                raw_bytes=raw_bytes,
                corpus_source=corpus_source,
            ),
            None,
        )

    if ext in {".html", ".htm", ".xhtml"}:
        parser = _HtmlSectionExtractor()
        parser.feed(raw_bytes.decode("utf-8", errors="replace"))
        parser.close()
        return (
            _split_plain_into_sections(
                raw_text=parser.extracted(),
                filename=filename,
                source_format="html",
                raw_bytes=raw_bytes,
                corpus_source=corpus_source,
            ),
            None,
        )

    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(raw_bytes))
        extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
        if not extracted.strip():
            raise ValueError(f"PDF {filename} contains no extractable text.")
        return (
            _split_plain_into_sections(
                raw_text=extracted,
                filename=filename,
                source_format="pdf",
                raw_bytes=raw_bytes,
                corpus_source=corpus_source,
            ),
            None,
        )

    raise ValueError(f"Unsupported corpus file extension: {ext}")


@dataclass(frozen=True)
class KnowledgeCorpus:
    """In-memory corpus store with corpus-derived jurisdictions, attributions, and presets."""

    corpus_source: str
    sections_by_id: dict[str, CorpusSection]
    sections_by_jurisdiction: dict[str, list[CorpusSection]]
    jurisdictions: dict[str, JurisdictionConfig]
    attributions: list[CorpusAttribution]
    presets: list[PresetScenario]
    amendment_presets: list[AmendmentPreset]

    def validate_jurisdictions(self, codes: list[str]) -> list[str]:
        """Validate selected jurisdiction codes against ingested corpus."""
        unknown = [code for code in codes if code not in self.jurisdictions]
        if unknown:
            supported = ", ".join(sorted(self.jurisdictions))
            raise ValueError(
                f"Unsupported jurisdiction code(s): {', '.join(unknown)}. Available: {supported}"
            )
        return codes

    def list_sections(self, jurisdictions: list[str] | None = None) -> list[CorpusSection]:
        """Return all sections or filter to selected jurisdictions."""
        if not jurisdictions:
            return list(self.sections_by_id.values())
        result: list[CorpusSection] = []
        for code in jurisdictions:
            result.extend(self.sections_by_jurisdiction.get(code.upper(), []))
        return result

    def get_section(self, section_id: str) -> CorpusSection | None:
        """Retrieve a section by exact ID."""
        return self.sections_by_id.get(section_id)


def _derive_dynamic_presets(
    sections: list[CorpusSection],
    jurisdictions: dict[str, JurisdictionConfig],
) -> tuple[list[PresetScenario], list[AmendmentPreset]]:
    """Synthesize demo feature & simulated amendment presets from loaded corpus signals."""
    combined = " ".join(s.verbatim_text.lower() for s in sections)
    clauses: list[str] = []
    if any(k in combined for k in ("emotion", "biometric", "voice")):
        clauses.append("uses voice AI to detect customer emotion")
    if any(k in combined for k in ("erase", "delete", "right to be forgotten")):
        clauses.append("stores full support and payment transcripts for 5 years")
    if any(
        k in combined for k in ("third country", "international transfer", "payments data in india")
    ):
        clauses.append(
            "transfers raw transaction and support records to an overseas analytics vendor"
        )
    if any(k in combined for k in ("child", "under age 13", "16 years")):
        clauses.append("onboards teen users aged 13+")
    if any(k in combined for k in ("hours", "cyber incidents", "breach")):
        clauses.append("logs security incidents under a 72-hour response SLA")
    if any(k in combined for k in ("supervisory authority", "audit", "examination")):
        clauses.append("handles regulator audit examination requests")

    if not clauses:
        clauses.append(
            "processes user data across borders with 5-year retention and automated profiling"
        )

    all_jurs = list(jurisdictions.keys())
    demo_feature = (
        f"Global enterprise financial and customer support platform that {', '.join(clauses)} "
        f"across {', '.join(all_jurs)}."
    )

    presets = [
        PresetScenario(
            id="preset-corpus-conflict-demo",
            title="Corpus Conflict Demo (Auto-Derived)",
            description="Triggers overlapping erasure/retention, localization/audit, breach-window, and consent rules present in the active corpus.",
            feature_description=demo_feature,
            jurisdictions=all_jurs,
            sector=Sector.FINTECH if len(all_jurs) >= 2 else Sector.AI,
        )
    ]

    if len(all_jurs) >= 2:
        presets.append(
            PresetScenario(
                id="preset-ai-youth-demo",
                title="AI Voice & Minor Consent Scenario",
                description="Tests emotion inference, biometric voice capture, and minor age thresholds across active regions.",
                feature_description=(
                    f"AI customer assistant capturing voice recordings and emotion signals for users aged 13+ "
                    f"while sharing analytics across borders in {', '.join(all_jurs[:4])}."
                ),
                jurisdictions=all_jurs[:4],
                sector=Sector.AI,
            )
        )

    # Derive a simulated amendment preset directly from a real loaded section with a numeric window.
    amendment_presets: list[AmendmentPreset] = []
    hour_re = re.compile(r"\b(\d+)\s+hours\b", re.IGNORECASE)
    for sec in sections:
        m = hour_re.search(sec.verbatim_text)
        if m:
            old_val = int(m.group(1))
            new_val = 6 if old_val > 6 else 2
            patched = hour_re.sub(f"{new_val} hours", sec.verbatim_text, count=1)
            amendment_presets.append(
                AmendmentPreset(
                    id="amend-tighten-breach-window",
                    label=f"SIMULATED AMENDMENT: Tighten {sec.section_id} ({old_val}h -> {new_val}h)",
                    description=f"Tightens statutory notification deadline in {sec.instrument} {sec.section_number} from {old_val} hours to {new_val} hours.",
                    target_section_id=sec.section_id,
                    operation="modify",
                    new_text=patched,
                )
            )
            break

    if not amendment_presets and sections:
        target = sections[0]
        amendment_presets.append(
            AmendmentPreset(
                id="amend-add-24h-window",
                label=f"SIMULATED AMENDMENT: Add 24 hours SLA to {target.section_id}",
                description=f"Appends a strict 24 hours notification requirement to {target.section_id}.",
                target_section_id=target.section_id,
                operation="modify",
                new_text=f"{target.verbatim_text} Controllers must notify supervisory authorities within 24 hours of discovery.",
            )
        )

    return presets, amendment_presets


def build_knowledge_corpus(
    sections: list[CorpusSection],
    corpus_source: str,
) -> KnowledgeCorpus:
    """Assemble a validated KnowledgeCorpus from parsed unmodified sections."""
    if not sections:
        raise EmptyCorpusError("Corpus contains zero sections; cannot initialize LexForge.")

    sections_by_id: dict[str, CorpusSection] = {}
    sections_by_jurisdiction: dict[str, list[CorpusSection]] = {}
    jur_names: dict[str, str] = {}
    jur_instruments: dict[str, set[str]] = {}
    attributions_map: dict[tuple[str, str], CorpusAttribution] = {}

    for sec in sections:
        code = sec.jurisdiction.upper()
        sections_by_id[sec.section_id] = sec
        sections_by_jurisdiction.setdefault(code, []).append(sec)
        jur_names.setdefault(code, sec.jurisdiction_name)
        jur_instruments.setdefault(code, set()).add(sec.instrument)
        attr_key = (sec.instrument, sec.source_url)
        if attr_key not in attributions_map:
            attributions_map[attr_key] = CorpusAttribution(
                instrument=sec.instrument,
                jurisdiction=code,
                source_url=sec.source_url,
                attribution=sec.attribution or corpus_source,
                retrieved_at=sec.retrieved_at,
                source_sha256=sec.source_sha256,
            )

    jurisdictions = {
        code: JurisdictionConfig(
            code=code,
            name=jur_names[code],
            section_count=len(secs),
            instruments=sorted(jur_instruments[code]),
        )
        for code, secs in sorted(sections_by_jurisdiction.items())
    }

    presets, amendment_presets = _derive_dynamic_presets(
        list(sections_by_id.values()),
        jurisdictions,
    )

    return KnowledgeCorpus(
        corpus_source=corpus_source,
        sections_by_id=sections_by_id,
        sections_by_jurisdiction=sections_by_jurisdiction,
        jurisdictions=jurisdictions,
        attributions=list(attributions_map.values()),
        presets=presets,
        amendment_presets=amendment_presets,
    )


def load_corpus_from_dir(
    corpus_dir: Path,
    *,
    allow_synthetic: bool = False,
) -> KnowledgeCorpus:
    """Ingest all supported corpus files from CORPUS_DIR, failing loudly if empty."""
    if not corpus_dir.exists() or not corpus_dir.is_dir():
        raise EmptyCorpusError(
            f"CORPUS_DIR '{corpus_dir}' does not exist. Supply a valid corpus or upload files."
        )

    supported_exts = {".json", ".md", ".txt", ".html", ".htm", ".xhtml", ".pdf"}
    files = sorted(
        p
        for p in corpus_dir.iterdir()
        if p.is_file() and p.suffix.lower() in supported_exts and p.name != "manifest.json"
    )
    if not files:
        raise EmptyCorpusError(
            f"CORPUS_DIR '{corpus_dir}' is empty (no supported .json/.md/.txt/.html/.pdf files)."
        )

    all_sections: list[CorpusSection] = []
    detected_source: str | None = None
    for file_path in files:
        raw_bytes = file_path.read_bytes()
        parsed, file_source = parse_corpus_bytes(
            filename=file_path.name,
            raw_bytes=raw_bytes,
            corpus_source="Custom corpus (CORPUS_DIR)",
            allow_synthetic=allow_synthetic,
        )
        if file_source:
            detected_source = file_source
        all_sections.extend(parsed)

    if not all_sections:
        raise EmptyCorpusError(f"CORPUS_DIR '{corpus_dir}' yielded zero valid sections.")

    final_source = detected_source or "Custom corpus (CORPUS_DIR)"
    return build_knowledge_corpus(all_sections, final_source)


def ingest_uploaded_files(
    files: list[tuple[str, bytes]],
    *,
    allow_synthetic: bool = False,
) -> KnowledgeCorpus:
    """Ingest uploaded judge-supplied corpus files into a session KnowledgeCorpus."""
    if not files:
        raise EmptyCorpusError("No corpus files provided in upload.")

    all_sections: list[CorpusSection] = []
    for filename, raw_bytes in files:
        parsed, _ = parse_corpus_bytes(
            filename=filename,
            raw_bytes=raw_bytes,
            corpus_source="Uploaded corpus",
            allow_synthetic=allow_synthetic,
        )
        all_sections.extend(parsed)

    return build_knowledge_corpus(all_sections, "Uploaded corpus")


def load_corpus(
    settings: Settings | None = None, *, allow_synthetic: bool = False
) -> KnowledgeCorpus:
    """Load corpus from configured CORPUS_DIR."""
    cfg = settings or get_settings()
    return load_corpus_from_dir(cfg.corpus_dir, allow_synthetic=allow_synthetic)


@lru_cache(maxsize=1)
def get_corpus() -> KnowledgeCorpus:
    """Return cached default corpus."""
    return load_corpus()
