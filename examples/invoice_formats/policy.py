"""Matching policies for pre-selected candidates. Never post an unverified scan."""
import sys
from types import SimpleNamespace
import unicodedata

from documents import Bill, HEADINGS, HERE, cents

sys.path.insert(0, str(HERE.parents[1] / "src"))
from workflow_engine.erp_dispatcher import compute_idempotency_key


def ledger_key(source, bill):
    event = SimpleNamespace(source_doc_id=source, vendor=bill.supplier, total_eur=bill.total / 100)
    return compute_idempotency_key(event)


def fold(label):
    letters = unicodedata.normalize("NFD", label.casefold())
    return " ".join("".join(c for c in letters if not unicodedata.combining(c)).split())


LABELS = {fold(h): "number" for h in HEADINGS}
LABELS.update({"buyer": "buyer", "supplier": "supplier", "series": "series",
               "date": "issued", "total eur": "total", "tax eur": "tax", "net eur": "net"})


def fields(text):
    """Parse only supported labels. Keep failed fields and repeated labels unusable."""
    result = {}
    seen = set()
    for line in text.splitlines():
        label, sep, value = line.partition(":")
        field = LABELS.get(fold(label))
        if not (field and sep):
            continue
        if field in seen:
            result.pop(field, None)
            continue
        seen.add(field)
        value = value.strip()
        if field in ("total", "net", "tax"):
            try:
                result[field] = cents(value)
            except ValueError:
                pass
        elif value not in ("", "-"):
            result[field] = value
    return result


def decide(original, candidate, *, shortcut=False, trusted_ids=False):
    """Only structured control records have authoritative identifiers here."""
    if not original.valid():
        return "review"
    if shortcut:
        return ("one" if candidate.get("supplier") == original.supplier
                and candidate.get("total") == original.total else "review")
    try:
        bill = Bill(**candidate)
        if not bill.valid():
            return "review"
    except (ValueError, TypeError):
        return "review"
    if original == bill:
        return "one"
    if trusted_ids and original.key != bill.key:
        return "two"
    return "review"
