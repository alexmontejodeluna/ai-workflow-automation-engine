import unittest

from evaluate import cohort, partitions
from linkage import (FIELDS, GRID, Rank, choose, compare, fit, measure, pairs,
                     project, propose, rank)


class LinkageTests(unittest.TestCase):
    def test_only_allowlisted_fields(self):
        row = dict.fromkeys(FIELDS, " Test  Case ")
        projected = project(row)
        row.update(rec_id="ID", soc_sec_id="ignored", date_of_birth="ignored")
        self.assertEqual(project(row), projected)
        self.assertEqual(projected, ("test case",) * 5)

    def test_blanks_never_create_evidence(self):
        self.assertEqual(compare("", ""), "missing")
        empty = {"a": ("",) * 5}
        self.assertEqual(list(pairs(empty, empty)), [])
        self.assertIsNone(propose(rank(empty, empty, {}), "first")["a"])

    def test_bigram_overlap(self):
        self.assertEqual(compare("matilda", "matilde"), "similar")
        self.assertEqual(compare("a", "b"), "different")

    def test_partitions_are_disjoint_and_order_invariant(self):
        keys = [str(i) for i in range(5000)]
        a, b, c = partitions(keys)
        self.assertEqual([len(a), len(b), len(c)], [2000, 1000, 2000])
        self.assertEqual(len(set(a + b + c)), 5000)
        self.assertEqual((a, b, c), partitions(reversed(keys)))

    def test_only_reference_side_is_masked(self):
        rows = {str(i): ("",) * 5 for i in range(100)}
        full = cohort(rows, rows, rows, 0)
        crm, erp, truth = cohort(rows, rows, rows, 20)
        self.assertEqual((crm, truth), (full[0], full[2]))
        self.assertEqual(len(set(truth.values()) - set(erp)), 20)
        self.assertFalse(set(crm) & set(erp))

    def test_ranking_learns_from_agreements(self):
        rows = {"x": ("ana", "a", "1", "via", "xx"), "y": ("eva", "b", "1", "cl", "yy")}
        truth = {k: k for k in rows}
        model, counts = fit(rows, rows, truth)
        self.assertEqual(counts, [2, 2])
        result = rank(rows, rows, model)
        self.assertEqual(propose(result, "first"), truth)
        self.assertEqual(propose(result, "exact"), truth)

    def test_ties_and_collisions_are_deferred(self):
        tie = {"a": Rank("x", 10, 0)}
        self.assertIsNone(propose(tie, 2)["a"])
        collision = dict.fromkeys("ab", Rank("x", 10, 7, "x"))
        for rule in ("exact", 2):
            self.assertEqual(propose(collision, rule), dict.fromkeys("ab"))

    def test_one_candidate_is_not_proof(self):
        result = {"a": Rank("b", -1, float("inf"))}
        self.assertEqual(propose(result, "first"), {"a": "b"})
        self.assertEqual(propose(result, 0), {"a": None})

    def test_choose_only_from_clean_thresholds(self):
        stats = {k: {"wrong": int(k < 2), "correct": 50 - min(k, 50)} for k in GRID}
        self.assertEqual(choose(stats), 2)
        stats[2]["wrong"] = 1
        self.assertEqual(choose(stats), 4)

    def test_distinguish_new_customers_and_missed_links(self):
        truth = dict(zip("abcd", "wxyz"))
        actual = {"a": "x", "b": "x", "c": None, "d": "x"}
        self.assertEqual(measure(actual, truth, {"w", "x", "y"}),
                         dict(correct=1, wrong=2, wrong_absent=1, review=1, review_known=1))

    def test_incomplete_or_invalid_decisions_raise(self):
        for result in ({}, {"a": "unknown"}):
            with self.assertRaises(ValueError):
                measure(result, {"a": "x"}, {"x"})

    def test_duplicate_exact_key_goes_to_review(self):
        record = ("alma", "r", "1", "v", "zzz")
        table = {(k, "exact"): 4 for k in range(5)}
        leaders = rank({"src": record}, dict.fromkeys("xy", record), table)
        for policy in ("exact", 0):
            self.assertEqual(propose(leaders, policy), {"src": None})
