import os
import tempfile
import unittest

from memorymcp.importers import parse_markdown, import_file


class ImportersTest(unittest.TestCase):
    def test_parse_bullets_and_headings(self):
        md = (
            "# Conventions\n"
            "- always run tests before pushing\n"
            "- the api key lives in env\n"
            "\n"
            "## Build\n"
            "We use vite for the client.\n"
        )
        items = parse_markdown(md)
        claims = [c for c, _ in items]
        self.assertIn("always run tests before pushing", claims)
        self.assertIn("We use vite for the client.", claims)
        # heading carried as context
        headings = {c: h for c, h in items}
        self.assertEqual(headings["We use vite for the client."], "Build")

    def test_numbered_lists(self):
        items = parse_markdown("1. first rule\n2) second rule\n")
        self.assertEqual([c for c, _ in items], ["first rule", "second rule"])

    def test_import_file_all_unverified_and_redacted(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "CLAUDE.md")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("# Secrets\n- token = sk-abcdefghijklmnopqrstuvwx must stay secret\n")
            mems = import_file(p, repo="r")
            self.assertEqual(len(mems), 1)
            m = mems[0]
            self.assertEqual(m.status, "unverified")
            self.assertEqual(m.source, "import:CLAUDE.md")
            self.assertNotIn("sk-abcdefghijklmnopqrstuvwx", m.claim)


if __name__ == "__main__":
    unittest.main()
