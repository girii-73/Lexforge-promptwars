"""Tests for Simulated Amendment Engine, selective dependency re-evaluation, SpecDiff, and mid-run SSE."""

from __future__ import annotations

import asyncio
import json

import pytest
from app.agents.orchestrator import LexForgeOrchestrator
from app.config import Settings
from app.llm.cache import AnalysisLRUCache
from app.llm.mock_provider import MockProvider
from app.main import create_app
from app.models.analysis import AmendmentInput, AmendmentOperation, AnalysisRequest
from app.models.jurisdiction import Sector
from httpx import ASGITransport, AsyncClient
from tests.conftest import build_synthetic_test_corpus


@pytest.mark.asyncio
async def test_amendment_re_evaluates_only_impacted_items_and_keeps_unaffected() -> None:
    corpus = build_synthetic_test_corpus()
    cfg = Settings()
    orch = LexForgeOrchestrator(
        corpus=corpus,
        provider=MockProvider(),
        settings=cfg,
        cache=AnalysisLRUCache(),
    )
    req = AnalysisRequest(
        feature_description=(
            "Global fintech voice assistant retaining records for 5 years, inferring emotion, "
            "transferring logs overseas, and onboarding users aged 13+."
        ),
        jurisdictions=["ALPHA", "BETA", "GAMMA"],
        sector=Sector.FINTECH,
    )
    rep_v1 = await orch.analyze(req)
    assert rep_v1.architecture_spec.version == 1

    # Simulated amendment modifies ALPHA-ACT-SEC-2 from 72 hours to 6 hours (matching BETA-ACT-SEC-2)
    amd = AmendmentInput(
        id="AMD-SIM-1",
        target_section_id="ALPHA-ACT-SEC-2",
        operation=AmendmentOperation.MODIFY,
        new_text=(
            "Section 2 Breach notification. The controller shall notify the supervisory "
            "authority of a personal data breach not later than 6 hours after awareness."
        ),
        label="SIMULATED AMENDMENT",
    )
    rep_v2, diff = orch.apply_post_run_amendment(rep_v1, amd)

    assert diff.from_version == 1
    assert diff.to_version == 2
    assert diff.label == "SIMULATED AMENDMENT"
    assert len(rep_v2.spec_versions) == 2
    # Base corpus original text must never be mutated
    assert "72 hours" in corpus.sections_by_id["ALPHA-ACT-SEC-2"].verbatim_text
    # Breach conflict between ALPHA-ACT-SEC-2 and BETA-ACT-SEC-2 is resolved now that both are 6h!
    assert len(diff.resolved_conflict_ids) >= 1
    # Unaffected requirements remain object-identical and listed in unchanged_requirement_ids
    assert len(diff.unchanged_requirement_ids) >= 1
    v1_reqs_by_id = {r.req_id: r for r in rep_v1.policy_requirements}
    v2_reqs_by_id = {r.req_id: r for r in rep_v2.policy_requirements}
    for uid in diff.unchanged_requirement_ids:
        assert v2_reqs_by_id[uid] == v1_reqs_by_id[uid]


@pytest.mark.asyncio
async def test_mid_run_sse_amendment_streams_checkpoint_events_and_diff() -> None:
    corpus = build_synthetic_test_corpus()
    app = create_app(Settings(), corpus_override=corpus, allow_synthetic=True)
    transport = ASGITransport(app=app)
    run_id = "RUN-MIDTEST"

    async with AsyncClient(transport=transport, base_url="http://test") as client:

        async def post_amendment_shortly() -> None:
            await asyncio.sleep(0.15)
            res = await client.post(
                "/api/amendments",
                json={
                    "run_id": run_id,
                    "amendment": {
                        "id": "AMD-MID-1",
                        "target_section_id": "ALPHA-ACT-SEC-2",
                        "operation": "modify",
                        "new_text": (
                            "Section 2 Breach notification. Notify supervisory authority within 6 hours."
                        ),
                        "label": "SIMULATED AMENDMENT",
                    },
                },
            )
            assert res.status_code == 200
            assert res.json()["status"] == "queued_mid_run"

        sender = asyncio.create_task(post_amendment_shortly())
        sse_res = await client.post(
            f"/api/analyze/stream?run_id={run_id}&checkpoint_delay=0.5",
            json={
                "feature_description": (
                    "Fintech voice platform retaining records for 5 years and transferring data overseas."
                ),
                "jurisdictions": ["ALPHA", "BETA"],
                "sector": "fintech",
            },
        )
        await sender

        assert sse_res.status_code == 200
        body = sse_res.text
        for expected_event in (
            "event: run_started",
            "event: trace",
            "event: amendment_received",
            "event: impact_analysis",
            "event: re_evaluating",
            "event: spec_diff",
            "event: report",
        ):
            assert expected_event in body

        # Extract final report event and check v1 -> v2 versions
        last_report_line = [line for line in body.splitlines() if line.startswith("data:")][-1]
        report_json = json.loads(last_report_line[len("data:") :].strip())
        assert len(report_json["spec_versions"]) == 2
        assert report_json["latest_diff"]["label"] == "SIMULATED AMENDMENT"
