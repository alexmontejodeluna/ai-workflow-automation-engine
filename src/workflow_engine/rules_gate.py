"""Deterministic Business-Rule & Extraction-Confidence Gate before ERP Dispatch."""

from __future__ import annotations

from dataclasses import dataclass

from workflow_engine.schemas import IntakeEvent

APPROVED_VENDORS = {
    "Northwind Packaging SL",
    "Vega ColdChain SA",
    "Delta AgriTech Coop",
    "Solaria Retail Group",
    "Alba Components SL",
    "Orion Precision Labs",
    "Boreal Pharma Supply",
}

HIGH_VALUE_THRESHOLD_EUR = 10_000.0
MIN_EXTRACTION_CONFIDENCE = 0.85


@dataclass(frozen=True)
class GateDecision:
    action: str  # "DISPATCH_AUTO" | "HITL_APPROVAL" | "REJECT_TO_DLQ"
    code: str
    reason: str


def evaluate_business_rules(event: IntakeEvent) -> GateDecision:
    """Validate structured LLM output against strict ERP & compliance invariants."""
    if event.subtotal_eur <= 0.0 or event.vat_eur < 0.0 or event.total_eur <= 0.0:
        return GateDecision(
            "REJECT_TO_DLQ",
            "INVALID_AMOUNT",
            "Rejected negative or non-positive monetary values.",
        )

    if event.vendor.strip() not in APPROVED_VENDORS:
        return GateDecision(
            "REJECT_TO_DLQ",
            "INVALID_VENDOR",
            f"Vendor '{event.vendor}' is not on the approved supplier master.",
        )

    if abs((event.subtotal_eur + event.vat_eur) - event.total_eur) > 0.02:
        return GateDecision(
            "REJECT_TO_DLQ",
            "ARITHMETIC_MISMATCH",
            f"Subtotal ({event.subtotal_eur}) + VAT ({event.vat_eur}) != Total ({event.total_eur}).",
        )

    if event.total_eur >= HIGH_VALUE_THRESHOLD_EUR:
        return GateDecision(
            "HITL_APPROVAL",
            "HIGH_VALUE_THRESHOLD",
            f"Total €{event.total_eur:,.2f} >= €{HIGH_VALUE_THRESHOLD_EUR:,.0f} requires manager approval.",
        )

    if event.extraction_confidence < MIN_EXTRACTION_CONFIDENCE:
        return GateDecision(
            "HITL_APPROVAL",
            "LOW_CONFIDENCE",
            f"Extraction confidence {event.extraction_confidence:.2f} < {MIN_EXTRACTION_CONFIDENCE:.2f} requires verification.",
        )

    return GateDecision(
        "DISPATCH_AUTO",
        "APPROVED_STP",
        "Passed vendor master, arithmetic balance, amount bounds & confidence threshold.",
    )
