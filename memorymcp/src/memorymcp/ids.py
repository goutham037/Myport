"""ULID generation, stdlib only.

A ULID sorts lexicographically by time, which is handy for ids we also use as
creation order. 26 chars, Crockford base32.
"""
from __future__ import annotations

import os
import time

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"  # Crockford base32 (no I L O U)


def _encode(value: int, length: int) -> str:
    chars = []
    for _ in range(length):
        value, rem = divmod(value, 32)
        chars.append(_ALPHABET[rem])
    return "".join(reversed(chars))


def ulid(now_ms: int | None = None) -> str:
    """Return a 26-char ULID. ``now_ms`` lets tests pin the timestamp."""
    if now_ms is None:
        now_ms = int(time.time() * 1000)
    time_part = _encode(now_ms, 10)
    rand = int.from_bytes(os.urandom(10), "big")
    rand_part = _encode(rand, 16)
    return time_part + rand_part
