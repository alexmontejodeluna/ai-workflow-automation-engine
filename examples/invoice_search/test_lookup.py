from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3
import tempfile
import unittest

from lookup import open_archive, suggest
from search import Document


class AdapterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name)/"example ledger.sqlite"
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE invoice_snapshot(scope TEXT, number TEXT, issued TEXT, pence INTEGER)")
            db.executemany("INSERT INTO invoice_snapshot VALUES (?,?,?,?)", [
                ("A", "000042", "2026-03-03", 15730),
                ("A", "000043", "2026-03-03", 15731),
                ("B", "000099", "2026-03-03", 15730)])
        self.q = Document("000043", date(2026,3,3).toordinal(), 15730)

    def test_scoped_read_only_snapshot(self):
        before = self.db.read_bytes()
        idx = open_archive(self.db, "A")
        self.assertEqual(list(idx.by_id), ["000042", "000043"])
        self.assertEqual(suggest(idx, self.q)["candidates"][0]["reference"], "000042")
        self.assertEqual(self.db.read_bytes(), before)

    def test_policy_and_limit(self):
        idx = open_archive(self.db, "A")
        self.assertEqual(len(suggest(idx, self.q, policy="gate")["candidates"]),2)
        self.assertEqual(len(suggest(idx, self.q, policy="gate", limit=1)["candidates"]),1)
        with self.assertRaises(ValueError):
            suggest(idx, self.q, limit=0)

    def test_empty_never_approves(self):
        idx = open_archive(self.db, "B")
        self.assertEqual(suggest(idx, Document("",self.q.day,1)),
                         {"candidates": [], "action": "no_suggestion"})
        for scope in ("", "unknown"):
            with self.assertRaises(ValueError):
                open_archive(self.db,scope)

    def test_absent_database_is_not_created(self):
        missing = self.db.with_name("missing.db")
        with self.assertRaises(FileNotFoundError):
            open_archive(missing, "A")
        self.assertFalse(missing.exists())
