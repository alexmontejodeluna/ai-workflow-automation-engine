"""FastAPI Service for Idempotent Enterprise AI Workflow Automation."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from workflow_engine.erp_dispatcher import IdempotentWorkflowEngine, SimulatedErpWebhookServer
from workflow_engine.schemas import IntakeEvent


def create_app(engine: IdempotentWorkflowEngine | None = None) -> FastAPI:
    erp_server = SimulatedErpWebhookServer()
    wf_engine = engine or IdempotentWorkflowEngine(erp_server=erp_server, db_path=":memory:", max_retries=3)

    app = FastAPI(title="Enterprise AI Workflow Automation Engine", version="0.1.0")
    app.state.engine = wf_engine

    @app.get("/healthz")
    def healthz() -> dict:
        return {"status": "ok", "erp_postings_count": len(wf_engine.erp.postings)}

    @app.post("/v1/workflows/intake")
    def submit_intake(event: IntakeEvent) -> dict:
        rec = wf_engine.process_event(event)
        return rec.model_dump()

    @app.get("/v1/workflows/approvals")
    def list_approvals() -> dict:
        items = wf_engine.list_approvals()
        return {"count": len(items), "items": items}

    @app.post("/v1/workflows/approvals/{workflow_id}/approve")
    def approve_item(workflow_id: str) -> dict:
        try:
            return wf_engine.approve_human_item(workflow_id).model_dump()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/v1/dlq")
    def list_dlq() -> dict:
        items = wf_engine.list_dlq()
        return {"count": len(items), "items": items}

    @app.post("/v1/dlq/replay")
    def replay_dlq() -> dict:
        replayed = wf_engine.replay_dlq()
        return {"replayed_count": len(replayed), "items": [r.model_dump() for r in replayed]}

    @app.get("/v1/metrics")
    def metrics() -> dict:
        rows = wf_engine.conn.execute("SELECT state, COUNT(*) AS n FROM idempotency_ledger GROUP BY state").fetchall()
        return {
            "ledger_states": {r["state"]: r["n"] for r in rows},
            "erp_postings_total": len(wf_engine.erp.postings),
            "pending_approvals": len([x for x in wf_engine.list_approvals() if x["status"] == "PENDING"]),
            "dlq_failed": len([x for x in wf_engine.list_dlq() if x["status"] == "FAILED"]),
        }

    return app
