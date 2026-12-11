"""Automated pytest suite verifying idempotency, business rules, retries, DLQ, HITL & FastAPI."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from workflow_engine.api import create_app
from workflow_engine.cli import main as cli_main
from workflow_engine.erp_dispatcher import IdempotentWorkflowEngine, SimulatedErpWebhookServer
from workflow_engine.schemas import IntakeEvent


def test_idempotency_deduplication_and_transient_recovery() -> None:
    erp = SimulatedErpWebhookServer()
    engine = IdempotentWorkflowEngine(erp_server=erp, db_path=":memory:", max_retries=3)

    ev = IntakeEvent(
        event_id="E-1",
        source_doc_id="DOC-1001",
        vendor="Northwind Packaging SL",
        department="procurement",
        subtotal_eur=1000.0,
        vat_eur=210.0,
        total_eur=1210.0,
        extraction_confidence=0.96,
        raw_summary="Packaging purchase invoice",
        simulated_erp_fault="transient_503",
    )
    r1 = engine.process_event(ev)
    assert r1.state == "COMPLETED" and r1.attempts == 2 and len(erp.postings) == 1

    # Duplicate webhook delivery MUST be skipped with ZERO extra ERP postings
    ev_dup = ev.model_copy(update={"event_id": "E-1-RETRY"})
    r2 = engine.process_event(ev_dup)
    assert r2.state == "DUPLICATE_SKIPPED" and r2.attempts == 0 and len(erp.postings) == 1


def test_hitl_approval_and_dlq_isolation() -> None:
    erp = SimulatedErpWebhookServer()
    engine = IdempotentWorkflowEngine(erp_server=erp, db_path=":memory:", max_retries=3)

    # High-value >= 10k routes cleanly to HITL Approval Queue
    big = IntakeEvent(
        event_id="E-BIG",
        source_doc_id="DOC-2001",
        vendor="Vega ColdChain SA",
        department="finance_ap",
        subtotal_eur=10000.0,
        vat_eur=2100.0,
        total_eur=12100.0,
        extraction_confidence=0.95,
        raw_summary="Annual cold-chain service",
    )
    r_big = engine.process_event(big)
    assert r_big.state == "PENDING_HUMAN_APPROVAL" and len(erp.postings) == 0

    r_app = engine.approve_human_item(r_big.workflow_id)
    assert r_app.state == "COMPLETED" and len(erp.postings) == 1

    # Arithmetic mismatch isolates directly to DLQ without touching ERP
    bad = IntakeEvent(
        event_id="E-BAD",
        source_doc_id="DOC-3001",
        vendor="Vega ColdChain SA",
        department="finance_ap",
        subtotal_eur=500.0,
        vat_eur=105.0,
        total_eur=999.0,
        extraction_confidence=0.97,
        raw_summary="Corrupted OCR arithmetic",
    )
    r_bad = engine.process_event(bad)
    assert r_bad.state == "DLQ_FAILED" and len(erp.postings) == 1
    assert len(engine.list_dlq()) == 1


def test_fastapi_workflow_endpoints() -> None:
    client = TestClient(create_app())
    assert client.get("/healthz").status_code == 200

    res1 = client.post(
        "/v1/workflows/intake",
        json={
            "event_id": "API-1",
            "source_doc_id": "DOC-API-1",
            "vendor": "Solaria Retail Group",
            "department": "operations",
            "subtotal_eur": 2000.0,
            "vat_eur": 420.0,
            "total_eur": 2420.0,
            "extraction_confidence": 0.72,  # low confidence -> HITL
            "raw_summary": "Low confidence scan",
        },
    )
    assert res1.status_code == 200 and res1.json()["state"] == "PENDING_HUMAN_APPROVAL"
    wf_id = res1.json()["workflow_id"]
    assert client.get("/v1/workflows/approvals").json()["count"] == 1

    app_res = client.post(f"/v1/workflows/approvals/{wf_id}/approve")
    assert app_res.status_code == 200 and app_res.json()["state"] == "COMPLETED"
    assert client.get("/v1/metrics").json()["erp_postings_total"] == 1


def test_cli_benchmark_end_to_end(tmp_path: Path) -> None:
    out_dir = tmp_path / "outputs"
    chart_path = tmp_path / "wf.png"
    assert cli_main(["benchmark", "--out-dir", str(out_dir), "--chart", str(chart_path)]) == 0

    report = json.loads((out_dir / "benchmark_report.json").read_text(encoding="utf-8"))
    by_name = {a["architecture"]: a for a in report["architectures"]}
    res = by_name["resilient_idempotent_engine"]
    naive = by_name["naive_direct_webhook"]

    assert report["total_events"] == 150
    assert res["duplicate_erp_postings"] == 0
    assert res["invalid_or_unapproved_postings"] == 0
    assert res["transient_recovery_pct"] == 100.0
    assert res["dlq_capture_pct"] == 100.0
    assert res["hitl_intercept_pct"] == 100.0
    assert res["valid_stp_completion_pct"] == 100.0
    assert res["estimated_rework_cost_eur"] == 0.0
    assert naive["estimated_rework_cost_eur"] > 1500.0
    assert chart_path.exists() and chart_path.stat().st_size > 40_000
