"""On-disk memory format: one reviewable Markdown file per memory.

This is the v2 sharing format, locked now (v1) so ``mm export`` already emits
exactly what v2 commits and v3 syncs. No YAML dependency: the frontmatter is a
flat key/value block, with ``evidence`` carried as one-line JSON.

Round-trip (Memory -> file -> Memory) is lossless for every stored field;
test_files asserts it.
"""
from __future__ import annotations

import json
import os

from .models import Memory

_SCALAR_FIELDS = (
    "id", "repo", "scope", "type", "source", "status",
    "supersedes", "created_at", "updated_at",
)


def to_markdown(m: Memory) -> str:
    fm: list[str] = ["---"]
    for key in _SCALAR_FIELDS:
        val = getattr(m, key)
        fm.append(f"{key}: {'' if val is None else val}")
    fm.append(f"reason: {'' if m.reason is None else m.reason}")
    fm.append(f"evidence: {json.dumps(m.evidence, separators=(',', ':'))}")
    fm.append("---")
    fm.append("")
    fm.append(m.claim)
    fm.append("")
    return "\n".join(fm)


def from_markdown(text: str) -> Memory:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing frontmatter")
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    meta: dict = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        key, _, raw = line.partition(":")
        key = key.strip()
        raw = raw.strip()
        if key == "evidence":
            meta["evidence"] = json.loads(raw) if raw else []
        elif key in ("reason", "supersedes") and raw == "":
            meta[key] = None
        else:
            meta[key] = raw
    claim = "\n".join(lines[end + 1:]).strip()
    meta["claim"] = claim
    known = set(Memory.__dataclass_fields__)
    return Memory(**{k: v for k, v in meta.items() if k in known})


def _filename(m: Memory) -> str:
    slug = "".join(c if c.isalnum() else "-" for c in m.claim.lower())[:40].strip("-")
    return f"{m.id}--{slug or 'memory'}.md"


def write_memory(directory: str, m: Memory) -> str:
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, _filename(m))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(to_markdown(m))
    return path


def read_dir(directory: str) -> list[Memory]:
    out: list[Memory] = []
    if not os.path.isdir(directory):
        return out
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(directory, name), "r", encoding="utf-8") as fh:
            out.append(from_markdown(fh.read()))
    return out
