"""Compare decisions on the same OCR reading. All money is in integer cents."""
from __future__ import annotations

import json
import re
from contextlib import closing
from pathlib import Path

from workflow_engine.erp_dispatcher import IdempotentWorkflowEngine, SimulatedErpWebhookServer
from workflow_engine.schemas import IntakeEvent

ROOT = Path(__file__).resolve().parent


def euros(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def documents():
    # Cross 6 amounts, 3 relationships and both row orders. Labels never enter the ERP.
    for index in range(36):
        factor = 1 + index // 6
        choice = index % 3
        offer = (10000, 2100, 12100)
        invoice = ((11000, 2310, 13310), (11000, 1100, 12100), offer)[choice]
        yield {
            "id": f"F-{index + 1:02d}",
            "offer_first": index % 6 < 3,
            "offer": [x * factor for x in offer],
            "invoice": [x * factor for x in invoice],
        }


def extract(lines):
    # Both selectors see the same text. Never reconstruct a missing amount.
    rows = []
    for line in lines:
        fields = line.strip().upper().split()
        if len(fields) != 4 or not all(re.fullmatch(r"[0-9]+[.,][0-9]{2}", x) for x in fields[1:]):
            continue
        values = [int(re.sub("[.,]", "", x)) for x in fields[1:]]
        rows.append((fields[0], values))
    # Fail closed when we cannot identify two possible rows.
    first = rows[0][1] if len(rows) == 2 else None
    labeled = [v for k, v in rows if k == "FACTURA"]
    exact = labeled[0] if len(labeled) == 1 else None
    return first, exact


def valid(values):
    return bool(values and values[0] > 0 and values[1] >= 0 and values[0] + values[1] == values[2])


def decide(original, revised):
    if not valid(original) or not valid(revised):
        return "review_missing"
    if original != revised:
        return "review_change"
    return "agree"


def event(doc, reading, version):
    base, tax, total = reading
    return IntakeEvent(
        event_id=f"{doc}-{version}", source_doc_id=doc, vendor="Alba Components SL",
        department="Purchasing", subtotal_eur=base / 100, vat_eur=tax / 100,
        total_eur=total / 100, extraction_confidence=0.97, raw_summary="Synthetic table"
    )


def dispatch(doc, versions):
    # Isolate each scenario in a fresh ledger. Keep receipts separate from submit attempts.
    erp = SimulatedErpWebhookServer()
    engine = IdempotentWorkflowEngine(erp)
    states, booked = [], []
    with closing(engine.conn):
        for version, values in versions:
            record = engine.process_event(event(doc, values, version))
            states.append(record.state)
            if record.state == "COMPLETED":
                booked.append(values)
        assert len(erp.postings) == len(booked)
    return {"states": states, "posted": booked}


def evaluate(doc, lines):
    a, b = extract(lines)
    decision = decide(a, b)
    reads = [(v, val) for v, val in [("A", a), ("B", b)] if valid(val)]
    key = doc["id"]
    # Ground truth is used only after dispatch, for scoring.
    return dict(doc, lines=lines, a=a, b=b, decision=decision,
                replay=dispatch(key, reads),
                late=dispatch(key, [("A", a)] if valid(a) else []),
                early=dispatch(key, [("B", b)] if decision == "agree" else []),
                label=dispatch(key, [("B", b)] if valid(b) else []))


def report(record):
    reads = record["reads"]
    if set(reads) != {d["id"] for d in documents()}:
        raise ValueError("Expected exactly the 36 document IDs")
    rows = [evaluate(d, reads[d["id"]]) for d in documents()]
    result = {
        "n": len(rows),
        "first_correct": sum(r["a"] == r["invoice"] for r in rows),
        "label_correct": sum(r["b"] == r["invoice"] for r in rows),
        "changes": sum(r["decision"] == "review_change" for r in rows),
        "missing": sum(r["decision"] == "review_missing" for r in rows),
    }
    for name in ("replay", "late", "early", "label"):
        posted = [r[name]["posted"] for r in rows]
        result[name] = dict(
            entries=sum(map(len, posted)),
            extra=sum(max(0, len(p) - 1) for p in posted),
            wrong=sum(any(v != r["invoice"] for v in r[name]["posted"]) for r in rows),
            clean=sum(r[name]["posted"] == [r["invoice"]] for r in rows),
            held=sum(not p for p in posted),
        )
    return {"env": record["env"], "summary": result, "rows": rows}


def read_log(text):
    record = {"reads": {}}
    for line in text.splitlines():
        if line.startswith("ENV "):
            record["env"] = json.loads(line[4:])
        if line.startswith("READ "):
            key, lines = json.loads(line[5:])
            if key in record["reads"]:
                raise ValueError("Duplicate ID")
            record["reads"][key] = lines
    return record


if __name__ == "__main__":
    import sys
    data = read_log(Path(sys.argv[1]).read_text(encoding="utf-8")) if len(sys.argv) > 1 else json.loads((ROOT / "record.json").read_text())
    output = report(data)
    print("SUMMARY", json.dumps(output["summary"], separators=(",", ":")))
    for row in output["rows"]:
        if row["b"] != row["invoice"] or row["a"] is None:
            print("INSPECT", row["id"], row["lines"])
