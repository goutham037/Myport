"""Check a memory's cited evidence against the repo. Read-only, never executes.

Evidence items look like: {"file": "src/a.py", "symbol": "foo", "dep": "flask"}
All three keys are optional. We only ever:
  - test that a path exists and read it as text,
  - substring-search for a symbol inside that text,
  - substring-search for a dep inside known manifest files.
No part of a memory is ever passed to a shell, eval, import, or interpreter.
That is the whole security posture of this module, and test_evidence asserts it.
"""
from __future__ import annotations

import os

_MANIFESTS = (
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "go.mod",
    "Cargo.toml",
    "pom.xml",
    "build.gradle",
)


def _read_text(path: str) -> str | None:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None


def check_item(item: dict, repo_root: str) -> dict:
    """Return {ok: bool, reason: str} for one evidence item."""
    file_rel = item.get("file")
    symbol = item.get("symbol")
    dep = item.get("dep")

    if file_rel:
        full = os.path.join(repo_root, file_rel)
        text = _read_text(full)
        if text is None:
            return {"ok": False, "reason": f"file not found: {file_rel}"}
        if symbol and symbol not in text:
            return {"ok": False, "reason": f"symbol {symbol!r} not in {file_rel}"}
        return {"ok": True, "reason": "file (and symbol) present"}

    if dep:
        for man in _MANIFESTS:
            text = _read_text(os.path.join(repo_root, man))
            if text and dep in text:
                return {"ok": True, "reason": f"dep {dep!r} in {man}"}
        return {"ok": False, "reason": f"dep {dep!r} not found in any manifest"}

    return {"ok": False, "reason": "evidence item names neither file nor dep"}


def verify(memory_evidence: list[dict], repo_root: str) -> dict:
    """Aggregate verdict for a memory's evidence list.

    status: 'insufficient' (no evidence), 'ok' (all items hold),
            'stale' (at least one item no longer holds).
    """
    if not memory_evidence:
        return {"status": "insufficient", "items": [], "message": "insufficient evidence"}
    results = [dict(item=it, **check_item(it, repo_root)) for it in memory_evidence]
    if all(r["ok"] for r in results):
        return {"status": "ok", "items": results, "message": "all evidence holds"}
    return {"status": "stale", "items": results, "message": "evidence no longer holds"}
