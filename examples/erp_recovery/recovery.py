"""One downstream boundary of an AI invoice pipeline. Python 3.11+, stdlib only."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sqlite3


@contextmanager
def database(path):
    with closing(sqlite3.connect(path, timeout=10)) as conn:
        with conn:
            yield conn


class Conflict(Exception):
    """The same business identity was seen with inconsistent financial data."""


@dataclass(frozen=True)
class Invoice:
    # IDs come from trusted master data. Do not use free-form model output as IDs.
    tenant: str
    supplier: str
    year: int
    series: str
    number: str
    eur_cents: int

    def __post_init__(self):
        for value in (self.tenant, self.supplier, self.series, self.number):
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                raise ValueError("Missing or noncanonical identifier")
        if type(self.year) is not int or not 1900 <= self.year <= 9999:
            raise ValueError("Invalid invoice year")
        if type(self.eur_cents) is not int or not 0 < self.eur_cents < 2**63:
            raise ValueError("Expected a positive EUR amount in integer cents")

    @property
    def key(self):
        # The total is deliberately absent. A correction must trigger a comparison.
        parts = [self.tenant, self.supplier, self.year, self.series, self.number]
        return hashlib.sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()


class Receiver:
    """Independent SQLite ERP simulator with optional atomic idempotency tokens."""
    def __init__(self, path: Path, *, tokens=True):
        self.path = path
        self.tokens = tokens
        self.writes = self.reads = 0
        with database(path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS postings (
                id INTEGER PRIMARY KEY, ref TEXT NOT NULL, cents INTEGER NOT NULL,
                token TEXT UNIQUE)""")
            db.execute("CREATE INDEX IF NOT EXISTS by_ref ON postings(ref)")

    def post(self, inv, *, keyed=True, fault="none"):
        if fault not in {"none", "before", "after"}:
            raise ValueError("Unknown fault")
        self.writes += 1
        if fault == "before":
            raise TimeoutError("No acknowledgement")
        token = inv.key if keyed and self.tokens else None
        with database(self.path) as db:
            row = db.execute("""INSERT INTO postings(ref,cents,token) VALUES (?,?,?)
                ON CONFLICT(token) DO NOTHING RETURNING id""",
                (inv.key, inv.eur_cents, token)).fetchone()
            if row:
                receipt = row[0]
            else:
                receipt, cents = db.execute(
                    "SELECT id,cents FROM postings WHERE token=?", (token,)).fetchone()
                if cents != inv.eur_cents:
                    raise Conflict
        # The receiver transaction has really committed before this fault.
        if fault == "after":
            raise TimeoutError("No acknowledgement")
        return receipt

    def lookup(self, inv, *, unavailable=False):
        self.reads += 1
        if unavailable:
            raise TimeoutError("Read path unavailable")
        with database(self.path) as db:
            rows = db.execute("SELECT id,cents FROM postings WHERE ref=?", (inv.key,)).fetchall()
        if not rows:
            return None
        if len(rows) != 1 or rows[0][1] != inv.eur_cents:
            raise Conflict
        return rows[0][0]


class Dispatcher:
    """Persist intent before sending. Never automatically reclaim an uncertain send."""
    def __init__(self, path: Path, receiver: Receiver):
        self.path = path
        self.receiver = receiver
        with database(path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS ledger (
                ref TEXT PRIMARY KEY, cents INTEGER NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('UNCERTAIN','DONE','CONFLICT')),
                receipt INTEGER)""")

    def status(self, inv):
        with database(self.path) as db:
            row = db.execute("SELECT cents,state,receipt FROM ledger WHERE ref=?",
                             (inv.key,)).fetchone()
        if row is None:
            return "NEW", None
        if row[0] != inv.eur_cents:
            raise Conflict
        return row[1], row[2]

    def _finish(self, inv, state, receipt=None):
        with database(self.path) as db:
            db.execute("""UPDATE ledger SET state=?,receipt=?
                WHERE ref=? AND cents=? AND state='UNCERTAIN'""",
                (state, receipt, inv.key, inv.eur_cents))
        return self.status(inv)

    def send(self, inv, fault="none"):
        with database(self.path) as db:
            claimed = db.execute("""INSERT INTO ledger VALUES (?,?,'UNCERTAIN',NULL)
                                ON CONFLICT(ref) DO NOTHING""",
                                (inv.key, inv.eur_cents)).rowcount
        if not claimed:
            return self.status(inv)
        try:
            receipt = self.receiver.post(inv, fault=fault)
        except TimeoutError:
            return self.status(inv)
        except Conflict:
            return self._finish(inv, "CONFLICT")
        return self._finish(inv, "DONE", receipt)

    def reconcile(self, inv, *, unavailable=False, retry_fault="none"):
        """One pass. At most one extra write, only to a token-aware receiver."""
        state, receipt = self.status(inv)
        if state != "UNCERTAIN":
            return state, receipt
        try:
            receipt = self.receiver.lookup(inv, unavailable=unavailable)
            if receipt is None:
                if not self.receiver.tokens:
                    return self.status(inv)  # Absence alone cannot rule out in-flight work.
                receipt = self.receiver.post(inv, fault=retry_fault)
        except TimeoutError:
            return self.status(inv)
        except Conflict:
            return self._finish(inv, "CONFLICT")
        return self._finish(inv, "DONE", receipt)
