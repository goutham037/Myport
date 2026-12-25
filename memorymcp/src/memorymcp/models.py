"""Dataclasses for the two records: Memory and Receipt."""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone

# One memory = one claim.
STATUSES = ("unverified", "approved", "stale", "superseded")
SCOPES = ("repo", "path", "global")
TYPES = ("decision", "gotcha", "convention", "fact")

# A valid source is either one of these, or an "import:<file>" string.
BASE_SOURCES = ("agent", "manual")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Memory:
    id: str
    repo: str
    claim: str
    scope: str = "repo"
    type: str = "fact"
    reason: str | None = None
    source: str = "agent"
    evidence: list[dict] = field(default_factory=list)
    status: str = "unverified"
    supersedes: str | None = None
    created_at: str = field(default_factory=now_iso)
    updated_at: str = field(default_factory=now_iso)

    def validate(self) -> None:
        if self.status not in STATUSES:
            raise ValueError(f"bad status: {self.status!r}")
        if self.scope not in SCOPES:
            raise ValueError(f"bad scope: {self.scope!r}")
        if self.type not in TYPES:
            raise ValueError(f"bad type: {self.type!r}")
        if not (self.source in BASE_SOURCES or self.source.startswith("import:")):
            raise ValueError(f"bad source: {self.source!r}")
        if not self.claim.strip():
            raise ValueError("claim must not be empty")

    def to_row(self) -> dict:
        d = asdict(self)
        d["evidence"] = json.dumps(self.evidence, separators=(",", ":"))
        return d

    @classmethod
    def from_row(cls, row) -> "Memory":
        d = dict(row)
        ev = d.get("evidence")
        d["evidence"] = json.loads(ev) if ev else []
        # keep only known fields
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class Receipt:
    id: str
    repo: str
    commit_sha: str | None = None
    test_command: str | None = None
    exit_code: int | None = None
    est_tokens: int = 0
    started_at: str = field(default_factory=now_iso)
    sealed_at: str | None = None
    recalled: list[dict] = field(default_factory=list)  # [{memory_id, est_tokens}]

    @property
    def sealed(self) -> bool:
        return self.sealed_at is not None
