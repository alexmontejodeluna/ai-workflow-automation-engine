import concurrent.futures
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest

from experiment import audit, cases
from recovery import Conflict, Dispatcher, Invoice, Receiver, database


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.erp = Receiver(self.root / "erp.db")
        self.db = self.root / "sender.db"
        self.worker = Dispatcher(self.db, self.erp)
        self.inv = Invoice("north", "V1", 2026, "A", "0007", 302500)

    def rows(self):
        with database(self.erp.path) as db:
            return db.execute("SELECT COUNT(*) FROM postings").fetchone()[0]

    def test_fault_matrix(self):
        rows = list(cases())
        self.assertEqual(len({x.key for x, _, _ in rows}), 100)
        self.assertEqual([sum(f == k for _, f, _ in rows) for k in ("none","before","after")],
                         [70, 10, 20])
        self.assertEqual([f for _, f, down in rows if down], ["before"]*2 + ["after"]*3)

    def test_lost_ack_survives_reopen(self):
        self.assertEqual(self.worker.send(self.inv, "after"), ("UNCERTAIN", None))
        self.assertEqual(self.rows(), 1)
        restarted = Dispatcher(self.db, Receiver(self.erp.path))
        self.assertEqual(restarted.send(self.inv), ("UNCERTAIN", None))
        self.assertEqual(restarted.reconcile(self.inv), ("DONE", 1))
        self.assertEqual(restarted.receiver.writes, 0)
        self.assertEqual(self.rows(), 1)

    def test_missing_before_commit(self):
        self.worker.send(self.inv, "before")
        self.assertEqual(self.rows(), 0)
        self.assertEqual(self.worker.reconcile(self.inv), ("DONE", 1))
        self.assertEqual(self.rows(), 1)

    def test_no_blind_retry_if_lookup_down(self):
        self.worker.send(self.inv, "after")
        self.assertEqual(self.worker.reconcile(self.inv, unavailable=True), ("UNCERTAIN", None))
        self.assertEqual(self.erp.writes, 1)
        self.assertEqual(self.worker.reconcile(self.inv), ("DONE", 1))

    def test_ack_lost_twice(self):
        self.worker.send(self.inv, "before")
        self.assertEqual(self.worker.reconcile(self.inv, retry_fault="after"), ("UNCERTAIN", None))
        self.assertEqual(self.worker.reconcile(self.inv), ("DONE", 1))
        self.assertEqual(self.rows(), 1)

    def test_changed_amount_is_a_conflict(self):
        self.worker.send(self.inv)
        altered = replace(self.inv, eur_cents=self.inv.eur_cents + 1)
        self.assertEqual(altered.key, self.inv.key)
        with self.assertRaises(Conflict):
            self.worker.send(altered)
        with self.assertRaises(Conflict):
            self.erp.post(altered)
        self.assertEqual(self.rows(), 1)

    def test_mismatch_found_during_lookup(self):
        self.worker.send(self.inv, "before")
        self.erp.post(replace(self.inv, eur_cents=110))
        self.assertEqual(self.worker.reconcile(self.inv), ("CONFLICT", None))
        self.assertEqual(self.rows(), 1)

    def test_multiple_matches_do_not_count_as_success(self):
        self.worker.send(self.inv, "before")
        for _ in range(2):
            self.erp.post(self.inv, keyed=False)
        self.assertEqual(self.worker.reconcile(self.inv), ("CONFLICT", None))
        self.assertEqual(self.rows(), 2)

    def test_legacy_receiver_without_tokens(self):
        legacy = Receiver(self.erp.path, tokens=False)
        worker = Dispatcher(self.db, legacy)
        worker.send(self.inv, "before")
        self.assertEqual(worker.reconcile(self.inv), ("UNCERTAIN", None))
        self.assertEqual(legacy.writes, 1)
        self.assertEqual(self.rows(), 0)

    def test_duplicate_after_success_is_local(self):
        self.assertEqual(self.worker.send(self.inv), self.worker.send(self.inv))
        self.assertEqual(self.erp.writes, 1)

    def test_independent_business_keys(self):
        for other in (self.inv, replace(self.inv, tenant="south"),
                      replace(self.inv, year=2025), replace(self.inv, supplier="V2"),
                      replace(self.inv, series="B"), replace(self.inv, number="0008")):
            self.worker.send(other)
        self.assertEqual(self.rows(), 6)

    def test_concurrent_local_claims(self):
        # Each thread opens its own SQLite connection. A loser may observe UNCERTAIN.
        barrier = threading.Barrier(8)
        def submit(_):
            barrier.wait(timeout=10)
            return self.worker.send(self.inv)[0]
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            states = list(pool.map(submit, range(8)))
        self.assertIn("DONE", states)
        self.assertLessEqual(set(states), {"DONE", "UNCERTAIN"})
        self.assertEqual(self.erp.writes, 1)
        self.assertEqual(self.rows(), 1)

    def test_concurrent_remote_writes(self):
        barrier = threading.Barrier(8)
        def send(_):
            receiver = Receiver(self.erp.path)
            barrier.wait(timeout=10)
            return receiver.post(self.inv)
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            self.assertEqual(list(pool.map(send, range(8))), [1] * 8)
        self.assertEqual(self.rows(), 1)

    def test_audit_rejects_false_receipt(self):
        with self.assertRaises(AssertionError):
            audit([(self.inv, "none", False)], self.erp, {self.inv.key: 999})

    def test_bad_identifiers_and_cents(self):
        for bad in (dict(tenant=" "), dict(number=""), dict(eur_cents=0),
                    dict(eur_cents=1.5), dict(eur_cents=True), dict(year=-1)):
            with self.assertRaises(ValueError):
                replace(self.inv, **bad)


if __name__ == "__main__":
    unittest.main()
