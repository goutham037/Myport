"""Strip secrets before anything is stored. Pattern-based and conservative.

Returns the redacted text plus the *kinds* of secret found (never the values),
so callers can log that redaction happened without re-leaking the secret.
"""
from __future__ import annotations

import re

_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----.*?-----END (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----", re.DOTALL)),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{20,}\b")),
    ("generic_assignment", re.compile(r"(?i)\b(?:api[_-]?key|secret|password|passwd|token)\b\s*[:=]\s*['\"]?([A-Za-z0-9._\-]{12,})['\"]?")),
]

REDACTION = "[REDACTED]"


def scan(text: str) -> list[str]:
    """Return the kinds of secret present in ``text`` (may repeat)."""
    found = []
    for kind, pat in _PATTERNS:
        if pat.search(text or ""):
            found.append(kind)
    return found


def redact(text: str) -> tuple[str, list[str]]:
    """Return (clean_text, kinds_found)."""
    if not text:
        return text, []
    found: list[str] = []
    out = text
    for kind, pat in _PATTERNS:
        if pat.search(out):
            found.append(kind)
            if kind == "generic_assignment":
                out = pat.sub(lambda m: m.group(0).replace(m.group(1), REDACTION), out)
            else:
                out = pat.sub(REDACTION, out)
    return out, found
