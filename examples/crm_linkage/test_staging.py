import sqlite3
import unittest

from staging import stage


class StageTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)

    def test_replay_does_not_duplicate_reviews_or_links(self):
        data = {"r1": "a", "r2": None, "r3": None}
        self.assertEqual(stage(self.db, "run", data), 3)
        self.assertEqual(stage(self.db, "run", data), 0)
        rows = self.db.execute("SELECT decision, count(*) FROM proposals GROUP BY decision")
        self.assertEqual(dict(rows), {"LINK": 1, "REVIEW": 2})

    def test_collision_rolls_back_whole_batch(self):
        with self.assertRaises(sqlite3.IntegrityError):
            stage(self.db, "run", {"r1": "x", "r2": "x"})
        self.assertEqual(self.db.execute("SELECT count(*) FROM proposals").fetchone()[0], 0)

    def test_cannot_rewrite_batch(self):
        stage(self.db, "run", {"src": None})
        with self.assertRaises(ValueError):
            stage(self.db, "run", {"src": "x"})
        self.assertEqual(self.db.execute("SELECT decision FROM proposals").fetchone()[0], "REVIEW")
