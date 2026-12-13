from unittest import TestCase
from audit import audit, frozen
from linkage import GRID, Rank, propose


class CollisionTests(TestCase):
    def setUp(self):
        self.leaders = {"one": Rank("A", 1, 4), "two": Rank("A", 3, 5),
                        "three": Rank("B", 8, 6)}

    def test_stricter_recalculated_cutoff_can_release_a_false_link(self):
        self.assertIsNone(propose(self.leaders, 0)["two"])
        self.assertEqual(propose(self.leaders, 2)["two"], "A")
        result = audit(self.leaders, {"one": "A", "two": "missing", "three": "B"}, {"A", "B"})
        self.assertEqual(result["change"]["new_errors"], 1)

    def test_frozen_collision_stays_blocked(self):
        for k in GRID:
            self.assertIsNone(frozen(self.leaders, k)["two"])

    def test_stricter_frozen_cutoff_is_a_subset(self):
        current = set(self.leaders)
        for k in GRID:
            keys = {s for s, ref in frozen(self.leaders, k).items() if ref is not None}
            self.assertLessEqual(keys, current)
            current = keys
        self.assertFalse(current)
