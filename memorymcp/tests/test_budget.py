import unittest

from memorymcp.budget import estimate_tokens, select_within_budget, memory_tokens
from memorymcp.models import Memory


def mk(claim):
    return Memory(id=claim, repo="r", claim=claim)


class BudgetTest(unittest.TestCase):
    def test_estimate(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertEqual(estimate_tokens("abcd"), 1)
        self.assertEqual(estimate_tokens("abcde"), 2)

    def test_select_caps_at_budget(self):
        mems = [mk("x" * 40) for _ in range(5)]  # ~10 tokens each
        kept, logged, total = select_within_budget(mems, budget=25)
        self.assertLessEqual(total, 25)
        self.assertEqual(len(kept), len(logged))
        self.assertTrue(total <= 25 and len(kept) <= 2)

    def test_logged_pairs_match_kept(self):
        mems = [mk("short")]
        kept, logged, total = select_within_budget(mems, budget=1000)
        self.assertEqual(logged[0][0], kept[0].id)
        self.assertEqual(logged[0][1], memory_tokens(kept[0]))

    def test_zero_budget_keeps_nothing(self):
        kept, logged, total = select_within_budget([mk("a")], budget=0)
        self.assertEqual(kept, [])
        self.assertEqual(total, 0)


if __name__ == "__main__":
    unittest.main()
