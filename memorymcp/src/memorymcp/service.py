"""Shared orchestration used by both the CLI and the MCP server.

Keeping recall/remember logic here (not in the server) means the CLI and the
server behave identically, and the server stays a thin adapter.
"""
from __future__ import annotations

from . import DEFAULT_RECALL_BUDGET
from .budget import select_within_budget
from .ids import ulid
from .models import Memory
from .redact import redact
from .store import Store


class Service:
    def __init__(self, store: Store):
        self.store = store

    def remember(
        self,
        repo: str,
        claim: str,
        *,
        reason: str | None = None,
        type: str = "fact",
        scope: str = "repo",
        source: str = "agent",
        evidence: list[dict] | None = None,
    ) -> dict:
        """Store a memory. Agent writes always land as 'unverified'.

        Secrets are stripped from claim and reason before anything is written.
        """
        clean_claim, f1 = redact(claim)
        clean_reason, f2 = redact(reason or "") if reason else (None, [])
        m = Memory(
            id=ulid(),
            repo=repo,
            claim=clean_claim,
            reason=clean_reason or None,
            type=type,
            scope=scope,
            source=source,
            status="unverified",  # never trusted on write
            evidence=evidence or [],
        )
        mid = self.store.remember(m)
        return {"id": mid, "status": m.status, "redacted": sorted(set(f1 + f2))}

    def recall(
        self, repo: str, query: str, budget: int = DEFAULT_RECALL_BUDGET, limit: int = 20
    ) -> dict:
        """Return memories within a token budget, and log what was returned to
        the repo's current open receipt."""
        hits = self.store.recall(repo, query, limit=limit)
        kept, logged, total = select_within_budget(hits, budget)
        receipt = self.store.open_receipt(repo)
        if logged:
            self.store.log_recall(receipt.id, logged)
        return {
            "receipt_id": receipt.id,
            "est_tokens": total,
            "memories": [
                {
                    "id": m.id,
                    "claim": m.claim,
                    "reason": m.reason,
                    "type": m.type,
                    "status": m.status,
                    "source": m.source,
                    "evidence": m.evidence,
                }
                for m in kept
            ],
        }

    def forget(self, memory_id: str) -> dict:
        return {"forgotten": self.store.forget(memory_id)}
