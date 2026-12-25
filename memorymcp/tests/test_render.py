import unittest

from memorymcp.models import Memory, Receipt
from memorymcp.render import render_receipt, render_status, render_suspects
from memorymcp.store import Store


class RenderTest(unittest.TestCase):
    def test_failing_receipt_shows_suspect_block(self):
        r = Receipt(id="R1", repo="/repo", commit_sha="abc123def456789", test_command="pytest",
                    exit_code=1, est_tokens=42, sealed_at="now",
                    recalled=[{"memory_id": "M1", "est_tokens": 42}])
        mems = {"M1": Memory(id="M1", repo="/repo", claim="use python 3.10", status="approved")}
        out = render_receipt(r, mems)
        self.assertIn("FAIL (exit 1)", out)
        self.assertIn("suspect", out)
        self.assertIn("correlation, not cause", out)
        self.assertIn("use python 3.10", out)

    def test_passing_receipt_has_no_suspect_block(self):
        r = Receipt(id="R1", repo="/repo", exit_code=0, sealed_at="now",
                    recalled=[{"memory_id": "M1", "est_tokens": 5}])
        mems = {"M1": Memory(id="M1", repo="/repo", claim="fine", status="approved")}
        out = render_receipt(r, mems)
        self.assertIn("PASS (exit 0)", out)
        self.assertNotIn("correlation, not cause", out)

    def test_open_receipt_prompts_for_test(self):
        out = render_receipt(Receipt(id="R", repo="/r"), {})
        self.assertIn("OPEN", out)
        self.assertIn("mm test", out)

    def test_forgotten_memory_still_rendered(self):
        r = Receipt(id="R", repo="/r", exit_code=0, sealed_at="n",
                    recalled=[{"memory_id": "GONE", "est_tokens": 3}])
        out = render_receipt(r, {"GONE": None})
        self.assertIn("forgotten since", out)

    def test_output_is_ascii_only(self):
        """A UnicodeEncodeError on a Windows console would kill the demo."""
        r = Receipt(id="R", repo="/r", exit_code=1, sealed_at="n",
                    recalled=[{"memory_id": "M", "est_tokens": 1}])
        mems = {"M": Memory(id="M", repo="/r", claim="x", status="unverified")}
        for out in (render_receipt(r, mems),
                    render_suspects([{"memory_id": "M", "failed_with": 1, "passed_with": 0,
                                      "claim": "x", "status": "unverified"}]),
                    render_status({"unverified": 1}, 1, r)):
            out.encode("ascii")  # raises if any non-ascii slipped in

    def test_suspects_empty_state_guides(self):
        self.assertIn("no sealed receipts yet", render_suspects([]))

    def test_long_claim_is_truncated(self):
        r = Receipt(id="R", repo="/r", exit_code=0, sealed_at="n",
                    recalled=[{"memory_id": "M", "est_tokens": 1}])
        mems = {"M": Memory(id="M", repo="/r", claim="z" * 200, status="approved")}
        out = render_receipt(r, mems)
        self.assertTrue(all(len(line) < 120 for line in out.splitlines()))


class TallyTest(unittest.TestCase):
    def setUp(self):
        self.s = Store(":memory:")

    def tearDown(self):
        self.s.close()

    def _sealed(self, mid, exit_code):
        rec = self.s.open_receipt("r")
        self.s.log_recall(rec.id, [(mid, 5)])
        self.s.seal_receipt(rec.id, "sha", "pytest", exit_code)

    def test_tally_counts_pass_and_fail(self):
        mid = self.s.remember(Memory(id="", repo="r", claim="c", status="approved"))
        self._sealed(mid, 1)
        self._sealed(mid, 1)
        self._sealed(mid, 0)
        rows = self.s.memory_tally("r")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["failed_with"], 2)
        self.assertEqual(rows[0]["passed_with"], 1)

    def test_unsealed_receipts_excluded(self):
        mid = self.s.remember(Memory(id="", repo="r", claim="c", status="approved"))
        rec = self.s.open_receipt("r")
        self.s.log_recall(rec.id, [(mid, 5)])  # never sealed
        self.assertEqual(self.s.memory_tally("r"), [])

    def test_tally_survives_forget(self):
        mid = self.s.remember(Memory(id="", repo="r", claim="c", status="approved"))
        self._sealed(mid, 1)
        self.s.forget(mid)
        rows = self.s.memory_tally("r")
        self.assertEqual(rows[0]["claim"], "(forgotten since)")
        self.assertEqual(rows[0]["status"], "gone")

    def test_status_counts(self):
        self.s.remember(Memory(id="", repo="r", claim="a", status="approved"))
        self.s.remember(Memory(id="", repo="r", claim="b", status="unverified"))
        self.s.remember(Memory(id="", repo="r", claim="c", status="unverified"))
        self.assertEqual(self.s.status_counts("r"), {"approved": 1, "unverified": 2})


if __name__ == "__main__":
    unittest.main()
