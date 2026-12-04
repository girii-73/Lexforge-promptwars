"""Shared text normalization and format-specific extraction for official regulatory sources."""

from __future__ import annotations

import io
import re
import unicodedata
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

from pypdf import PdfReader


def normalize_verbatim(text: str) -> str:
    """Apply Unicode NFC normalization and collapse runs of whitespace to single spaces."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


class _HtmlToTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        _ = attrs
        if tag in ("script", "style", "noscript"):
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript") and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag in ("p", "div", "li", "tr", "td", "th", "br", "h1", "h2", "h3", "h4", "section"):
            self._parts.append(" ")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._parts.append(data)

    def text(self) -> str:
        return normalize_verbatim("".join(self._parts))


def extract_html_text(raw_html: str) -> str:
    """Convert HTML or XHTML markup into whitespace-normalized plain text."""
    parser = _HtmlToTextParser()
    parser.feed(raw_html)
    parser.close()
    return parser.text()


def extract_xml_text(raw_xml: str) -> str:
    """Extract all plain text from an XML document."""
    root = ET.fromstring(raw_xml)
    return normalize_verbatim(" ".join(root.itertext()))


def extract_pdf_text(raw_bytes: bytes) -> str:
    """Extract plain text from a text-based PDF document."""
    reader = PdfReader(io.BytesIO(raw_bytes))
    pages_text = [page.extract_text() or "" for page in reader.pages]
    return normalize_verbatim("\n".join(pages_text))
