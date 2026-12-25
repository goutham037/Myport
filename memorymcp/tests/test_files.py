import tempfile
import unittest

from memorymcp.files import to_markdown, from_markdown, write_memory, read_dir
from memorymcp.models import Memory


def rich_memory():
    return Memory(
        id="01ABC",
        repo="/path/to/repo",
        claim="the client build is vite, not webpack\nmulti-line body",
        scope="repo",
        type="decision",
        reason="from Build section",
        source="import:CLAUDE.md",
        evidence=[{"file": "vite.config.ts", "symbol": "defineConfig"}],
        status="approved",
        supersedes=None,
        created_at="2026-12-23T00:00:00+00:00",
        updated_at="2026-12-23T00:00:00+00:00",
    )


class FilesTest(unittest.TestCase):
    def test_round_trip_lossless(self):
        m = rich_memory()
        back = from_markdown(to_markdown(m))
        for fld in m.__dataclass_fields__:
            self.assertEqual(getattr(back, fld), getattr(m, fld), f"field {fld} differs")

    def test_write_and_read_dir(self):
        with tempfile.TemporaryDirectory() as d:
            write_memory(d, rich_memory())
            mems = read_dir(d)
            self.assertEqual(len(mems), 1)
            self.assertEqual(mems[0].id, "01ABC")

    def test_empty_optional_fields(self):
        m = Memory(id="z", repo="r", claim="bare claim")
        back = from_markdown(to_markdown(m))
        self.assertIsNone(back.reason)
        self.assertIsNone(back.supersedes)
        self.assertEqual(back.evidence, [])


if __name__ == "__main__":
    unittest.main()
