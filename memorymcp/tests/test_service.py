import unittest

from memorymcp.service import Service
from memorymcp.store import Store


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.svc = Service(self.store)

    def tearDown(self):
        self.store.close()

    def test_remember_is_unverified_and_redacted(self):
        res = self.svc.remember("r", "token = sk-abcdefghijklmnopqrstuvwx stays")
        self.assertEqual(res["status"], "unverified")
        self.assertIn("openai_key", res["redacted"])
        m = self.store.get(res["id"])
        self.assertNotIn("sk-abcdefghijklmnopqrstuvwx", m.claim)

    def test_recall_logs_to_open_receipt(self):
        self.svc.remember("r", "the api uses flask")
        self.store.set_status(self.store.list_memories("r")[0].id, "approved")
        res = self.svc.recall("r", "flask")
        self.assertEqual(len(res["memories"]), 1)
        rec = self.store.open_receipt("r")
        self.assertEqual(rec.id, res["receipt_id"])
        self.assertEqual(len(rec.recalled), 1)
        self.assertGreater(rec.est_tokens, 0)

    def test_recall_respects_budget(self):
        for i in range(10):
            mid = self.svc.remember("r", "x" * 80 + f" item {i} flask")["id"]
            self.store.set_status(mid, "approved")
        res = self.svc.recall("r", "flask", budget=30)
        self.assertLessEqual(res["est_tokens"], 30)
        self.assertLess(len(res["memories"]), 10)


if __name__ == "__main__":
    unittest.main()
