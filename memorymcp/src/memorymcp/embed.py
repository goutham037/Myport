"""Local embeddings — deferred to a later milestone (v1 ships FTS-only).

This stub documents the seam. When enabled (``pip install -e ".[embed]"``), a
small local model (e.g. fastembed's MiniLM) would embed a memory's claim and the
vector would be stored in the ``embeddings`` table the schema already reserves.
Recall would then blend FTS rank with cosine similarity. No LLM API calls, ever.

Keeping this FTS-only for v1 is deliberate: zero third-party dependencies and a
light one-command install, which matters for the "60-second demo" goal.
"""
from __future__ import annotations

ENABLED = False


def is_available() -> bool:
    """True once an embedding backend is installed and wired up."""
    return ENABLED


def embed(text: str) -> list[float]:
    raise NotImplementedError(
        "embeddings are deferred in v1; install the 'embed' extra and implement "
        "a local backend here"
    )
