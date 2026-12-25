import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

from memorymcp import cli
from memorymcp.store import Store


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.db = os.path.join(self.root, "index.db")
        os.environ["MEMORYMCP_DB"] = self.db
        self.cwd = os.getcwd()
        os.chdir(self.root)

    def tearDown(self):
        os.chdir(self.cwd)
        os.environ.pop("MEMORYMCP_DB", None)
        self.tmp.cleanup()

    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(argv)
        return code, buf.getvalue()

    def test_mm_test_records_failing_exit_code(self):
        code, out = self.run_cli(["test", "--", sys.executable, "-c", "import sys; sys.exit(3)"])
        self.assertEqual(code, 3)
        s = Store(self.db)
        try:
            rec = s.latest_receipt(self.root)
            self.assertIsNotNone(rec)
            self.assertEqual(rec.exit_code, 3)
            self.assertTrue(rec.sealed)
        finally:
            s.close()

    def test_mm_test_records_passing_exit_code(self):
        code, _ = self.run_cli(["test", "--", sys.executable, "-c", "import sys; sys.exit(0)"])
        self.assertEqual(code, 0)
        s = Store(self.db)
        try:
            self.assertEqual(s.latest_receipt(self.root).exit_code, 0)
        finally:
            s.close()

    def test_recall_then_test_links_memory_to_receipt(self):
        self.run_cli(["remember", "the api uses flask"])
        s = Store(self.db); mid = s.list_memories(self.root)[0].id; s.set_status(mid, "approved"); s.close()
        self.run_cli(["recall", "flask"])
        self.run_cli(["test", "--", sys.executable, "-c", "import sys; sys.exit(1)"])
        s = Store(self.db)
        try:
            rec = s.latest_receipt(self.root)
            self.assertEqual(rec.exit_code, 1)
            self.assertEqual(len(rec.recalled), 1)
            # failing test -> the recalled memory is flagged suspect (derived)
            self.assertEqual(s.suspect_memories(rec.id), [mid])
        finally:
            s.close()

    def test_approve_writes_memory_file(self):
        _, out = self.run_cli(["remember", "use python 3.13"])
        s = Store(self.db); mid = s.list_memories(self.root)[0].id; s.close()
        code, out = self.run_cli(["approve", mid])
        self.assertEqual(code, 0)
        files = [f for f in os.listdir(os.path.join(self.root, ".memory")) if f.endswith(".md")]
        self.assertEqual(len(files), 1)

    def test_import_creates_unverified(self):
        p = os.path.join(self.root, "AGENTS.md")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("- run lint before commit\n- prefer small PRs\n")
        code, out = self.run_cli(["import", p])
        self.assertEqual(code, 0)
        s = Store(self.db)
        try:
            mems = s.list_memories(self.root)
            self.assertEqual(len(mems), 2)
            self.assertTrue(all(m.status == "unverified" for m in mems))
        finally:
            s.close()

    def test_export_writes_memories_and_full_receipt_history(self):
        self.run_cli(["remember", "the api uses flask"])
        self.run_cli(["test", "--", sys.executable, "-c", "import sys; sys.exit(0)"])
        self.run_cli(["test", "--", sys.executable, "-c", "import sys; sys.exit(1)"])
        code, _ = self.run_cli(["export"])
        self.assertEqual(code, 0)
        md = os.path.join(self.root, ".memory")
        with open(os.path.join(md, "receipts.json"), encoding="utf-8") as fh:
            receipts = json.load(fh)
        self.assertEqual(len(receipts), 2)  # both sealed receipts, not just latest
        self.assertEqual({r["exit_code"] for r in receipts}, {0, 1})
        files = [f for f in os.listdir(md) if f.endswith(".md")]
        self.assertEqual(len(files), 1)

    def test_check_flags_stale_evidence(self):
        from memorymcp.files import write_memory
        from memorymcp.models import Memory
        md = os.path.join(self.root, ".memory")
        write_memory(md, Memory(id="a", repo=self.root, claim="cites a ghost",
                                evidence=[{"file": "does-not-exist.py"}], status="approved"))
        code, out = self.run_cli(["check"])
        self.assertEqual(code, 1)
        self.assertIn("stale evidence", out)


if __name__ == "__main__":
    unittest.main()
