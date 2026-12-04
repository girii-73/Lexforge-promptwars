"""Tests for corpus-agnostic ingestion (.json/.md/.txt/.html/.pdf), empty-dir failure, and verify_corpus."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
import pytest
from app.config import Settings
from app.knowledge.corpus_adapter import (
    EmptyCorpusError,
    ingest_uploaded_files,
    load_corpus_from_dir,
)
from app.main import create_app
from httpx import ASGITransport, AsyncClient
from pypdf import PdfWriter

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from verify_corpus import verify_corpus_dir  # noqa: E402


def _make_minimal_pdf_bytes(text: str) -> bytes:
    """Create a tiny valid text-based PDF in memory without external assets."""
    # Use a minimal valid PDF 1.4 stream with Helvetica text operator
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("ascii")
        + stream
        + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    _ = PdfWriter  # verify pypdf is importable
    return bytes(out)


def test_empty_corpus_fails_loudly(tmp_path: Path) -> None:
    with pytest.raises(EmptyCorpusError):
        load_corpus_from_dir(tmp_path)

    with pytest.raises(EmptyCorpusError):
        load_corpus_from_dir(tmp_path / "missing_dir")


def test_synthetic_sections_rejected_in_runtime(tmp_path: Path) -> None:
    synth_file = tmp_path / "synth.json"
    synth_file.write_text(
        json.dumps(
            {
                "sections": [
                    {
                        "section_id": "SYN-1",
                        "jurisdiction": "SYN",
                        "instrument": "Fake",
                        "section_number": "1",
                        "verbatim_text": "Synthetic text only.",
                        "synthetic": True,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Synthetic test fixture"):
        load_corpus_from_dir(tmp_path, allow_synthetic=False)

    ok = load_corpus_from_dir(tmp_path, allow_synthetic=True)
    assert "SYN-1" in ok.sections_by_id


def test_ingests_json_md_txt_html_and_pdf_preserving_original_text(tmp_path: Path) -> None:
    md_text = "# Article 1 Erasure\nData subject shall have right to erasure within 24 hours."
    txt_text = "Section 2 Breach Notice\nEntities shall report incidents within 6 hours."
    html_text = "<html><body><section><h2>Section 3 Storage</h2><p>Data must be stored only in Region X.</p></section></body></html>"
    pdf_bytes = _make_minimal_pdf_bytes("Section 4 Audit access shall be granted to regulators.")
    json_bytes = json.dumps(
        [
            {
                "section_id": "ZETA-CODE-S5",
                "jurisdiction": "ZETA",
                "instrument": "Zeta Fictional Code",
                "section_number": "Section 5",
                "verbatim_text": "Section 5 Retention period of five years applies.",
                "synthetic": False,
            }
        ]
    ).encode("utf-8")

    corpus = ingest_uploaded_files(
        [
            ("alpha_rules.md", md_text.encode("utf-8")),
            ("beta_rules.txt", txt_text.encode("utf-8")),
            ("gamma_rules.html", html_text.encode("utf-8")),
            ("delta_rules.pdf", pdf_bytes),
            ("zeta_rules.json", json_bytes),
        ]
    )
    assert corpus.corpus_source == "Uploaded corpus"
    assert {"ALPHA", "BETA", "GAMMA", "DELTA", "ZETA"}.issubset(set(corpus.jurisdictions.keys()))
    assert (
        corpus.sections_by_id["ZETA-CODE-S5"].verbatim_text
        == "Section 5 Retention period of five years applies."
    )
    assert any("Article 1 Erasure" in s.verbatim_text for s in corpus.sections_by_id.values())
    assert any("Audit access" in s.verbatim_text for s in corpus.sections_by_id.values())


@pytest.mark.asyncio
async def test_api_upload_and_reset_corpus_replaces_session_corpus() -> None:
    app = create_app(Settings())
    transport = ASGITransport(app=app)
    uploaded_md = (
        b"# Section 1 Custom Localization\n"
        b"All records shall be stored only in Delta within local systems.\n"
        b"# Section 2 Custom Notification\n"
        b"Incidents shall be reported within 4 hours.\n"
    )

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        up = await client.post(
            "/api/corpus",
            files={"files": ("delta_custom.md", uploaded_md, "text/markdown")},
        )
        assert up.status_code == 200
        data = up.json()
        assert data["corpus_source"] == "Uploaded corpus"
        assert [j["code"] for j in data["jurisdictions"]] == ["DELTA"]

        reset = await client.post("/api/corpus/reset")
        assert reset.status_code == 200
        assert (
            reset.json()["corpus_source"] == "Team-compiled starter corpus (official public texts)"
        )


def test_verify_corpus_script_passes_and_catches_mismatch(tmp_path: Path) -> None:
    corpus_payload = {
        "corpus_source": "Test",
        "sections": [
            {
                "section_id": "SYN-1",
                "jurisdiction": "SYN",
                "instrument": "Fictional Act",
                "section_number": "Sec 1",
                "verbatim_text": "Controllers shall report breaches within 12 hours.",
                "source_url": "https://official.example/act.html",
                "source_format": "html",
            }
        ],
    }
    (tmp_path / "starter_corpus.json").write_text(json.dumps(corpus_payload), encoding="utf-8")

    ok_transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            200,
            text="<html><body><p>Controllers shall report breaches within 12 hours.</p></body></html>",
        )
    )
    ok_res = verify_corpus_dir(tmp_path, transport=ok_transport)
    assert ok_res["passed"] is True
    assert ok_res["verified_count"] == 1

    bad_transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            200,
            text="<html><body><p>Controllers shall report breaches within 99 hours.</p></body></html>",
        )
    )
    bad_res = verify_corpus_dir(tmp_path, transport=bad_transport)
    assert bad_res["passed"] is False
    assert len(bad_res["failed_sections"]) == 1
