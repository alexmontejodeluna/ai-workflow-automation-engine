"""SQLite Idempotent Workflow Engine, Bounded Retries, HITL Queue & Replayable DLQ."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from dataclasses import dataclass

from workflow_engine.rules_gate import evaluate_business_rules
from workflow_engine.schemas import IntakeEvent, WorkflowRecord


@dataclass(frozen=True)
class WebhookDispatchResult:
    ok: bool
    status_code: int
    posting_id: str | None = None
    error: str = ""


class SimulatedErpWebhookServer:
    """In-memory ERP accounting webhook receiver tracking all posted and duplicate records."""

    def __init__(self) -> None:
        self.postings: list[dict] = []
        self._attempt_tracker: dict[str, int] = {}

    def erp_post(self, event: IntakeEvent) -> WebhookDispatchResult:
        seen = self._attempt_tracker.get(event.event_id, 0) + 1
        self._attempt_tracker[event.event_id] = seen

        if event.simulated_erp_fault == "permanent_422":
            return WebhookDispatchResult(False, 422, error="422 Unprocessable ERP Schema Payload")

        if event.simulated_erp_fault == "transient_503" and seen == 1:
            return WebhookDispatchResult(False, 503, error="503 ERP Gateway Timeout on attempt 1")

        posting_id = f"ERP-{len(self.postings) + 1:05d}"
        self.postings.append(
            {
                "posting_id": posting_id,
                "event_id": event.event_id,
                "source_doc_id": event.source_doc_id,
                "vendor": event.vendor,
                "total_eur": event.total_eur,
            }
        )
        return WebhookDispatchResult(True, 200, posting_id=posting_id)


def compute_idempotency_key(event: IntakeEvent) -> str:
    payload = f"{event.source_doc_id.strip().upper()}|{event.vendor.strip().lower()}|{event.total_eur:.2f}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class IdempotentWorkflowEngine:
    """Durable SQLite workflow engine: Rules Gate -> Idempotency Ledger -> Bounded Retries -> HITL & DLQ."""

    def __init__(
        self,
        erp_server: SimulatedErpWebhookServer,
        db_path: str = ":memory:",
        max_retries: int = 3,
    ) -> None:
        self.erp = erp_server
        self.max_retries = max_retries
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_tables()

    def _init_tables(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS idempotency_ledger (
                idempotency_key TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL,
                source_doc_id TEXT NOT NULL,
                state TEXT NOT NULL,
                attempts INTEGER NOT NULL,
                erp_posting_id TEXT,
                reason TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS human_approval_queue (
                workflow_id TEXT PRIMARY KEY,
                idempotency_key TEXT NOT NULL,
                event_json TEXT NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDING'
            );
            CREATE TABLE IF NOT EXISTS dead_letter_queue (
                workflow_id TEXT PRIMARY KEY,
                idempotency_key TEXT NOT NULL,
                event_json TEXT NOT NULL,
                error_trace TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'FAILED'
            );
            """
        )
        self.conn.commit()

    def process_event(self, event: IntakeEvent) -> WorkflowRecord:
        idem_key = compute_idempotency_key(event)

        # 1. Idempotency check BEFORE any downstream dispatch
        existing = self.conn.execute(
            "SELECT * FROM idempotency_ledger WHERE idempotency_key = ?",
            (idem_key,),
        ).fetchone()
        if existing is not None:
            return WorkflowRecord(
                workflow_id=existing["workflow_id"],
                idempotency_key=idem_key,
                source_doc_id=event.source_doc_id,
                state="DUPLICATE_SKIPPED",
                attempts=0,
                erp_posting_id=existing["erp_posting_id"],
                reason=f"Idempotent duplicate skipped (already {existing['state']} under {existing['workflow_id']}).",
            )

        wf_id = f"WF-{uuid.uuid4().hex[:10].upper()}"
        gate = evaluate_business_rules(event)

        # 2. Permanent rule failures isolate directly to DLQ
        if gate.action == "REJECT_TO_DLQ":
            return self._record_dlq(wf_id, idem_key, event, gate.reason, attempts=0)

        # 3. High-value or low-confidence events pause cleanly in HITL Queue
        if gate.action == "HITL_APPROVAL":
            self.conn.execute(
                "INSERT INTO human_approval_queue (workflow_id, idempotency_key, event_json, reason, status) VALUES (?, ?, ?, ?, 'PENDING')",
                (wf_id, idem_key, event.model_dump_json(), gate.reason),
            )
            self._save_ledger(wf_id, idem_key, event.source_doc_id, "PENDING_HUMAN_APPROVAL", 0, None, gate.reason)
            return WorkflowRecord(
                workflow_id=wf_id,
                idempotency_key=idem_key,
                source_doc_id=event.source_doc_id,
                state="PENDING_HUMAN_APPROVAL",
                attempts=0,
                reason=gate.reason,
            )

        # 4. Bounded retry dispatch to ERP webhook (only retrying retryable 5xx/timeouts)
        attempts = 0
        last_err = ""
        for _ in range(self.max_retries):
            attempts += 1
            res = self.erp.erp_post(event)
            if res.ok:
                reason = "Completed cleanly on first attempt." if attempts == 1 else f"Recovered after transient ERP fault on attempt {attempts}."
                self._save_ledger(wf_id, idem_key, event.source_doc_id, "COMPLETED", attempts, res.posting_id, reason)
                return WorkflowRecord(
                    workflow_id=wf_id,
                    idempotency_key=idem_key,
                    source_doc_id=event.source_doc_id,
                    state="COMPLETED",
                    attempts=attempts,
                    erp_posting_id=res.posting_id,
                    reason=reason,
                )
            last_err = res.error
            if res.status_code == 422:
                break

        return self._record_dlq(wf_id, idem_key, event, last_err or "Exhausted bounded retries", attempts=attempts)

    def approve_human_item(self, workflow_id: str) -> WorkflowRecord:
        row = self.conn.execute(
            "SELECT * FROM human_approval_queue WHERE workflow_id = ?",
            (workflow_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"Workflow {workflow_id} not found in human approval queue.")
        if row["status"] == "APPROVED":
            led = self.conn.execute("SELECT * FROM idempotency_ledger WHERE workflow_id = ?", (workflow_id,)).fetchone()
            return WorkflowRecord(
                workflow_id=workflow_id,
                idempotency_key=row["idempotency_key"],
                source_doc_id=led["source_doc_id"],
                state="DUPLICATE_SKIPPED",
                attempts=0,
                erp_posting_id=led["erp_posting_id"],
                reason="Already approved and posted.",
            )

        event = IntakeEvent.model_validate_json(row["event_json"])
        res = self.erp.erp_post(event)
        if not res.ok:
            return self._record_dlq(workflow_id, row["idempotency_key"], event, res.error, attempts=1, update_existing=True)

        self.conn.execute("UPDATE human_approval_queue SET status = 'APPROVED' WHERE workflow_id = ?", (workflow_id,))
        self.conn.execute(
            "UPDATE idempotency_ledger SET state = 'COMPLETED', attempts = 1, erp_posting_id = ?, reason = ? WHERE workflow_id = ?",
            (res.posting_id, "Approved by human operator and dispatched to ERP.", workflow_id),
        )
        self.conn.commit()
        return WorkflowRecord(
            workflow_id=workflow_id,
            idempotency_key=row["idempotency_key"],
            source_doc_id=event.source_doc_id,
            state="COMPLETED",
            attempts=1,
            erp_posting_id=res.posting_id,
            reason="Approved by human operator and dispatched to ERP.",
        )

    def replay_dlq(self) -> list[WorkflowRecord]:
        rows = self.conn.execute("SELECT * FROM dead_letter_queue WHERE status = 'FAILED'").fetchall()
        replayed: list[WorkflowRecord] = []
        for row in rows:
            event = IntakeEvent.model_validate_json(row["event_json"])
            gate = evaluate_business_rules(event)
            if gate.action != "DISPATCH_AUTO" or event.simulated_erp_fault == "permanent_422":
                continue
            res = self.erp.erp_post(event)
            if res.ok:
                self.conn.execute("UPDATE dead_letter_queue SET status = 'REPLAYED' WHERE workflow_id = ?", (row["workflow_id"],))
                self.conn.execute(
                    "UPDATE idempotency_ledger SET state = 'COMPLETED', attempts = attempts + 1, erp_posting_id = ?, reason = ? WHERE workflow_id = ?",
                    (res.posting_id, "Successfully replayed from DLQ.", row["workflow_id"]),
                )
                self.conn.commit()
                replayed.append(
                    WorkflowRecord(
                        workflow_id=row["workflow_id"],
                        idempotency_key=row["idempotency_key"],
                        source_doc_id=event.source_doc_id,
                        state="COMPLETED",
                        attempts=1,
                        erp_posting_id=res.posting_id,
                        reason="Successfully replayed from DLQ.",
                    )
                )
        return replayed

    def list_approvals(self) -> list[dict]:
        rows = self.conn.execute("SELECT workflow_id, reason, status, event_json FROM human_approval_queue").fetchall()
        out = []
        for r in rows:
            ev = json.loads(r["event_json"])
            out.append({"workflow_id": r["workflow_id"], "status": r["status"], "reason": r["reason"], "source_doc_id": ev["source_doc_id"], "total_eur": ev["total_eur"], "vendor": ev["vendor"]})
        return out

    def list_dlq(self) -> list[dict]:
        rows = self.conn.execute("SELECT workflow_id, error_trace, status, event_json FROM dead_letter_queue").fetchall()
        out = []
        for r in rows:
            ev = json.loads(r["event_json"])
            out.append({"workflow_id": r["workflow_id"], "status": r["status"], "error_trace": r["error_trace"], "source_doc_id": ev["source_doc_id"], "vendor": ev["vendor"]})
        return out

    def _record_dlq(self, wf_id: str, idem_key: str, event: IntakeEvent, err: str, attempts: int, update_existing: bool = False) -> WorkflowRecord:
        self.conn.execute(
            "INSERT OR REPLACE INTO dead_letter_queue (workflow_id, idempotency_key, event_json, error_trace, status) VALUES (?, ?, ?, ?, 'FAILED')",
            (wf_id, idem_key, event.model_dump_json(), err),
        )
        if update_existing:
            self.conn.execute(
                "UPDATE idempotency_ledger SET state = 'DLQ_FAILED', attempts = ?, reason = ? WHERE workflow_id = ?",
                (attempts, err, wf_id),
            )
            self.conn.commit()
        else:
            self._save_ledger(wf_id, idem_key, event.source_doc_id, "DLQ_FAILED", attempts, None, err)
        return WorkflowRecord(
            workflow_id=wf_id,
            idempotency_key=idem_key,
            source_doc_id=event.source_doc_id,
            state="DLQ_FAILED",
            attempts=attempts,
            reason=err,
        )

    def _save_ledger(
        self,
        wf_id: str,
        idem_key: str,
        doc_id: str,
        state: str,
        attempts: int,
        posting_id: str | None,
        reason: str,
    ) -> None:
        self.conn.execute(
            "INSERT INTO idempotency_ledger VALUES (?, ?, ?, ?, ?, ?, ?)",
            (idem_key, wf_id, doc_id, state, attempts, posting_id, reason),
        )
        self.conn.commit()
