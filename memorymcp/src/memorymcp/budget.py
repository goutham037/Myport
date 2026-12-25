"""Token budgeting for recall. A recall never returns more than its budget.

Token estimate is deliberately crude and dependency-free: ~4 chars/token.
Good enough to cap payload size; it is reported as an estimate, not a bill.
"""
from __future__ import annotations

from .models import Memory

CHARS_PER_TOKEN = 4


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, (len(text) + CHARS_PER_TOKEN - 1) // CHARS_PER_TOKEN)


def memory_tokens(memory: Memory) -> int:
    parts = [memory.claim or "", memory.reason or ""]
    return estimate_tokens("\n".join(parts))


def select_within_budget(
    memories: list[Memory], budget: int
) -> tuple[list[Memory], list[tuple[str, int]], int]:
    """Greedily keep memories (in given order) until the budget is exhausted.

    Returns (kept, logged, total_tokens) where ``logged`` is
    [(memory_id, est_tokens)] for every kept memory, ready for log_recall.
    """
    kept: list[Memory] = []
    logged: list[tuple[str, int]] = []
    total = 0
    for m in memories:
        t = memory_tokens(m)
        if total + t > budget:
            continue
        kept.append(m)
        logged.append((m.id, t))
        total += t
    return kept, logged, total
