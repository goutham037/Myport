import threading
import unittest

from memorymcp.models import Memory
from memorymcp.store import Store


def mk(claim, repo="r", status="approved", **kw):
    return Memory(id="", repo=repo, claim=claim, status=status, **kw)


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.s = Store(":memory:")

    def tearDown(self):
        self.s.close()

    def test_insert_and_get(self):
        mid = self.s.remember(mk("the build uses vite"))
        got = self.s.get(mid)
        self.assertEqual(got.claim, "the build uses vite")
        self.assertEqual(got.repo, "r")

    def test_recall_fts(self):
        self.s.remember(mk("the api runs on flask"))
        self.s.remember(mk("the frontend uses react"))
        hits = self.s.recall("r", "flask api")
        self.assertEqual(len(hits), 1)
        self.assertIn("flask", hits[0].claim)

    def test_recall_scopes_to_repo(self):
        self.s.remember(mk("secret in repo A", repo="A"))
        self.assertEqual(self.s.recall("B", "secret"), [])

    def test_recall_excludes_superseded(self):
        old = self.s.remember(mk("use python 3.10"))
        self.s.supersede(old, mk("use python 3.13"))
        hits = self.s.recall("r", "python")
        claims = [h.claim for h in hits]
        self.assertIn("use python 3.13", claims)
        self.assertNotIn("use python 3.10", claims)

    def test_forget(self):
        mid = self.s.remember(mk("temporary note"))
        self.assertTrue(self.s.forget(mid))
        self.assertIsNone(self.s.get(mid))
        self.assertFalse(self.s.forget(mid))

    def test_forget_after_recall_is_allowed(self):
        """A memory logged into a receipt can still be forgotten; the receipt
        keeps the id as a historical record."""
        mid = self.s.remember(mk("will be recalled then forgotten"))
        rec = self.s.open_receipt("r")
        self.s.log_recall(rec.id, [(mid, 7)])
        self.assertTrue(self.s.forget(mid))
        self.assertIsNone(self.s.get(mid))
        # the receipt still references it
        reloaded = self.s._load_receipt(rec.id)
        self.assertEqual(reloaded.recalled[0]["memory_id"], mid)

    def test_status_transition(self):
        mid = self.s.remember(mk("x", status="unverified"))
        self.s.set_status(mid, "approved")
        self.assertEqual(self.s.get(mid).status, "approved")

    def test_fts_query_with_punctuation_does_not_crash(self):
        self.s.remember(mk("handles the C++ path & the (edge) case"))
        hits = self.s.recall("r", "C++ (edge)!!!")
        self.assertTrue(any("edge" in h.claim for h in hits))

    def test_suspect_memories_derived_from_failed_receipt(self):
        mid = self.s.remember(mk("flaky assumption"))
        rec = self.s.open_receipt("r")
        self.s.log_recall(rec.id, [(mid, 10)])
        self.s.seal_receipt(rec.id, "abc123", "pytest", exit_code=1)
        self.assertEqual(self.s.suspect_memories(rec.id), [mid])
        # status is NOT mutated by the correlation
        self.assertEqual(self.s.get(mid).status, "approved")

    def test_passing_receipt_has_no_suspects(self):
        mid = self.s.remember(mk("good assumption"))
        rec = self.s.open_receipt("r")
        self.s.log_recall(rec.id, [(mid, 10)])
        self.s.seal_receipt(rec.id, "abc", "pytest", exit_code=0)
        self.assertEqual(self.s.suspect_memories(rec.id), [])


    def test_usable_from_another_thread(self):
        """MCP hosts dispatch tools off the creating thread; the store must
        not raise sqlite3's cross-thread ProgrammingError."""
        mid = self.s.remember(mk("thread-safe claim", status="approved"))
        errors = []

        def work():
            try:
                self.s.recall("r", "thread-safe")
                rec = self.s.open_receipt("r")
                self.s.log_recall(rec.id, [(mid, 5)])
                self.s.seal_receipt(rec.id, "sha", "pytest", 0)
            except Exception as e:  # noqa: BLE001
                errors.append(e)

        t = threading.Thread(target=work)
        t.start()
        t.join()
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
