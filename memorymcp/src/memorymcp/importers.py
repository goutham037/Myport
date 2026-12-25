"""Import CLAUDE.md / AGENTS.md into memories, all as unverified.

Each bullet or standalone paragraph becomes one claim. The nearest preceding
heading is kept as light context on the claim. Secrets are stripped on the way
in. Nothing imported is ever trusted until ``mm approve``.
"""
from __future__ import annotations

import os

from .ids import ulid
from .models import Memory
from .redact import redact

_BULLET_PREFIXES = ("- ", "* ", "+ ")


def parse_markdown(text: str) -> list[tuple[str, str | None]]:
    """Return [(claim, heading_context)] from markdown."""
    items: list[tuple[str, str | None]] = []
    heading: str | None = None
    para: list[str] = []

    def flush_para():
        if para:
            joined = " ".join(para).strip()
            if joined:
                items.append((joined, heading))
            para.clear()

    for raw in text.splitlines():
        line = raw.rstrip()
        stripped = line.strip()
        if not stripped:
            flush_para()
            continue
        if stripped.startswith("#"):
            flush_para()
            heading = stripped.lstrip("#").strip() or None
            continue
        bullet = next((p for p in _BULLET_PREFIXES if stripped.startswith(p)), None)
        if bullet or (len(stripped) > 2 and stripped[0].isdigit() and stripped[1] in ".)"):
            flush_para()
            claim = stripped[len(bullet):].strip() if bullet else stripped[2:].strip()
            if claim:
                items.append((claim, heading))
            continue
        para.append(stripped)
    flush_para()
    return items


def import_file(path: str, repo: str) -> list[Memory]:
    """Build (unsaved) Memory objects from a CLAUDE.md/AGENTS.md file."""
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    source = f"import:{os.path.basename(path)}"
    memories: list[Memory] = []
    for claim, heading in parse_markdown(text):
        clean, _found = redact(claim)
        reason = f"from {heading}" if heading else None
        memories.append(
            Memory(
                id=ulid(),
                repo=repo,
                claim=clean,
                type="convention",
                reason=reason,
                source=source,
                status="unverified",
            )
        )
    return memories
