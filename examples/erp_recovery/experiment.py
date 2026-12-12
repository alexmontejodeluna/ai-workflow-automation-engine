"""Paired, deterministic fault injection. Count rows at the receiver independently."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from recovery import Dispatcher, Invoice, Receiver, database

ROOT = Path(__file__).resolve().parent
MODES = ("blind_retry", "keyed_retry", "lookup_then_key", "legacy_lookup")


def cases():
    for i in range(1, 101):
        fault = "none" if i <= 70 else "before" if i <= 80 else "after"
        unavailable = i in {71, 72, 81, 82, 83}
        inv = Invoice("T1", f"V{i % 7}", 2026, "A", f"{i:04d}", 25000 + i * 105)
        yield inv, fault, unavailable


def audit(rows, erp, receipts):
    expected = {inv.key: inv.eur_cents for inv, _, _ in rows}
    with database(erp.path) as db:
        postings = db.execute("SELECT id,ref,cents FROM postings").fetchall()
    counts = Counter(key for _, key, _ in postings)
    actual = {receipt: (key, cents) for receipt, key, cents in postings}
    if any(expected.get(ref) != cents for _, ref, cents in postings):
        raise AssertionError("Unexpected identity or amount in ERP")
    if any(actual.get(receipt) != (key, expected[key]) for key, receipt in receipts.items()):
        raise AssertionError("Confirmation without a matching ERP record")
    return dict(write_calls=erp.writes, lookups=erp.reads, erp_rows=len(postings),
                extra_rows=sum(n - 1 for n in counts.values()),
                missing=len(expected.keys() - counts.keys()),
                confirmed=len(receipts), unresolved=len(expected) - len(receipts))


def simulate(mode):
    if mode not in MODES:
        raise ValueError(mode)
    rows = list(cases())
    with TemporaryDirectory() as folder:
        root = Path(folder)
        erp = Receiver(root / "erp.db", tokens=mode != "legacy_lookup")
        dispatch = Dispatcher(root / "local.db", erp)
        waiting, receipts = [], {}
        for inv, fault, unavailable in rows:
            if mode in {"blind_retry", "keyed_retry"}:
                keyed = mode == "keyed_retry"
                try:
                    receipt = erp.post(inv, fault=fault, keyed=keyed)
                except TimeoutError:
                    receipt = erp.post(inv, keyed=keyed)
                receipts[inv.key] = receipt
                continue
            state, receipt = dispatch.send(inv, fault)
            if state == "UNCERTAIN":
                state, receipt = dispatch.reconcile(inv, unavailable=unavailable)
            if state == "DONE":
                receipts[inv.key] = receipt
            else:
                waiting.append(inv)
        first = audit(rows, erp, receipts)
        # Reopen the local database to avoid relying on process memory.
        restarted = Dispatcher(root / "local.db", erp)
        for inv in waiting:
            state, receipt = restarted.reconcile(inv)
            if state == "DONE":
                receipts[inv.key] = receipt
        return dict(first_pass=first, after_read_recovery=audit(rows, erp, receipts))


def experiment():
    return {mode: simulate(mode) for mode in MODES}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Compare with the committed record")
    args = parser.parse_args()
    measured = experiment()
    print(json.dumps(measured, indent=2))
    if args.check and measured != json.loads((ROOT / "results.json").read_text()):
        raise SystemExit("Results differ from the checked-in record")
