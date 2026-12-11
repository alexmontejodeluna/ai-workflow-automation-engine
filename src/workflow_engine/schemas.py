"""Pydantic v2 Schemas for Enterprise AI Workflow Automation Engine."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class IntakeEvent(BaseModel):
    event_id: str
    source_doc_id: str
    vendor: str
    department: str
    subtotal_eur: float
    vat_eur: float
    total_eur: float
    extraction_confidence: float = Field(ge=0.0, le=1.0)
    raw_summary: str
    simulated_erp_fault: Literal["none", "transient_503", "permanent_422"] = "none"
    expected_outcome: str = "COMPLETED"


class WorkflowRecord(BaseModel):
    workflow_id: str
    idempotency_key: str
    source_doc_id: str
    state: Literal[
        "COMPLETED",
        "PENDING_HUMAN_APPROVAL",
        "DUPLICATE_SKIPPED",
        "DLQ_FAILED",
    ]
    attempts: int
    erp_posting_id: str | None = None
    reason: str


class ArchitectureWorkflowMetrics(BaseModel):
    architecture: str
    total_events: int
    auto_completed_stp: int
    recovered_on_retry: int
    duplicates_skipped: int
    duplicate_erp_postings: int
    invalid_or_unapproved_postings: int
    transient_recovery_pct: float
    dlq_capture_pct: float
    hitl_intercept_pct: float
    valid_stp_completion_pct: float
    hitl_queued: int
    dlq_queued: int
    estimated_rework_cost_eur: float


class BenchmarkReport(BaseModel):
    total_events: int
    stream_breakdown: dict[str, int]
    architectures: list[ArchitectureWorkflowMetrics]
