"""Optional SQLite staging adapter. It never writes to the original CRM or ERP."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS proposals(
    batch TEXT NOT NULL, source_key TEXT NOT NULL, target_key TEXT,
    decision TEXT NOT NULL CHECK(decision IN ('LINK','REVIEW')),
    CHECK((decision='LINK') = (target_key IS NOT NULL)),
    PRIMARY KEY (batch, source_key), UNIQUE (batch, target_key)
)
"""


def stage(db: sqlite3.Connection, batch: str, decisions: dict) -> int:
    """Append one complete batch or fail. Replaying the same batch is a no-op."""
    if not batch or not decisions or any(not k or v == "" for k, v in decisions.items()):
        raise ValueError("Provide batch, source keys and either target keys or None")
    if db.in_transaction:
        raise ValueError("Use a dedicated staging connection")
    db.execute(SCHEMA)
    db.execute("BEGIN IMMEDIATE")
    try:
        existing = dict(db.execute(
            "SELECT source_key, target_key FROM proposals WHERE batch=?", (batch,)))
        if existing and existing != decisions:
            raise ValueError("This batch already holds different proposals")
        if not existing:
            db.executemany("INSERT INTO proposals VALUES (?, ?, ?, ?)",
                           ((batch, k, v, "REVIEW" if v is None else "LINK")
                            for k, v in decisions.items()))
        db.commit()
        return 0 if existing else len(decisions)
    except Exception:
        db.rollback()
        raise
