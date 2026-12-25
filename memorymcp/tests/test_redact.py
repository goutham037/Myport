import unittest

from memorymcp.redact import redact, scan, REDACTION


class RedactTest(unittest.TestCase):
    def test_aws_key(self):
        clean, found = redact("key is AKIAIOSFODNN7EXAMPLE here")
        self.assertIn("aws_access_key", found)
        self.assertNotIn("AKIAIOSFODNN7EXAMPLE", clean)
        self.assertIn(REDACTION, clean)

    def test_openai_key(self):
        clean, found = redact("token sk-abcdefghijklmnopqrstuvwx done")
        self.assertIn("openai_key", found)
        self.assertNotIn("sk-abcdefghijklmnopqrstuvwx", clean)

    def test_generic_assignment_keeps_label(self):
        clean, found = redact('password = "hunter2hunter2"')
        self.assertIn("generic_assignment", found)
        self.assertNotIn("hunter2hunter2", clean)
        self.assertIn("password", clean)

    def test_private_key_block(self):
        text = "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----"
        clean, found = redact(text)
        self.assertIn("private_key_block", found)
        self.assertNotIn("abc", clean)

    def test_clean_text_untouched(self):
        text = "the build uses vite and tailwind"
        clean, found = redact(text)
        self.assertEqual(clean, text)
        self.assertEqual(found, [])

    def test_scan_does_not_mutate(self):
        self.assertIn("aws_access_key", scan("AKIAIOSFODNN7EXAMPLE"))


if __name__ == "__main__":
    unittest.main()
