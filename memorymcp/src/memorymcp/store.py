"""SQLite store with FTS5 search. The only module that touches SQL.

v1 is FTS-only. Semantic embeddings are deferred (see ``embed.py`` stub); the
schema reserves an ``embeddings`` table so adding them later is not a migration
of the memory table itself.
"""
from __future__ import annotations

import re
import sqlite3
import threading
from contextlib import contextmanager

from .ids import ulid
from .models import Memory, Receipt, now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id          TEXT PRIMARY KEY,
    repo        TEXT NOT NULL,
    scope       TEXT NOT NULL DEFAULT 'repo',
    type        TEXT NOT NULL DEFAULT 'fact',
    claim       TEXT NOT NULL,
    reason      TEXT,
    source      TEXT NOT NULL DEFAULT 'agent',
    evidence    TEXT NOT NULL DEFAULT '[]',
    status      TEXT NOT NULL DEFAULT 'unverified',
    supersedes  TEXT REFERENCES memories(id),
    content_hash TEXT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(
    claim, reason, content='memories', content_rowid='rowid'
);

CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
    INSERT INTO memory_fts(rowid, claim, reason) VALUES (new.rowid, new.claim, new.reason);
END;
CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
    INSERT INTO memory_fts(memory_fts, rowid, claim, reason) VALUES('delete', old.rowid, old.claim, old.reason);
END;
CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE ON memories BEGIN
    INSERT INTO memory_fts(memory_fts, rowid, claim, reason) VALUES('delete', old.rowid, old.claim, old.reason);
    INSERT INTO memory_fts(rowid, claim, reason) VALUES (new.rowid, new.claim, new.reason);
END;

CREATE TABLE IF NOT EXISTS embeddings (
    memory_id TEXT PRIMARY KEY REFERENCES memories(id) ON DELETE CASCADE,
    vector    BLOB NOT NULL,
    dim       INTEGER NOT NULL,
    model     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS receipts (
    id           TEXT PRIMARY KEY,
    repo         TEXT NOT NULL,
    commit_sha   TEXT,
    test_command TEXT,
    exit_code    INTEGER,
    est_tokens   INTEGER NOT NULL DEFAULT 0,
    started_at   TEXT NOT NULL,
    sealed_at    TEXT
);

-- memory_id is deliberately NOT a foreign key: a receipt is an immutable
-- record of what was recalled at the time, so forgetting a memory later must
-- not be blocked and the receipt keeps the id for the audit trail.
CREATE TABLE IF NOT EXISTS recalled (
    receipt_id TEXT NOT NULL REFERENCES receipts(id) ON DELETE CASCADE,
    memory_id  TEXT NOT NULL,
    est_tokens INTEGER NOT NULL,
    PRIMARY KEY (receipt_id, memory_id)
);
"""

_TOKEN = re.compile(r"[A-Za-z0-9_]+")


def _fts_query(text: str) -> str:
    """Turn free text into a safe FTS5 MATCH string: OR of quoted tokens."""
    tokens = _TOKEN.findall(text or "")
    if not tokens:
        return ""
    return " OR ".join(f'"{t}"' for t in tokens)


class Store:
    def __init__(self, db_path: str = ":memory:"):
        self.db_path = db_path
        # check_same_thread=False: MCP hosts dispatch tool handlers on worker
        # threads, so the connection must be usable off the creating thread.
        # A re-entrant lock serializes access (local, low-concurrency use).
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        with self._lock:
            self.conn.close()

    @contextmanager
    def _tx(self):
        with self._lock:
            try:
                yield self.conn
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise

    @contextmanager
    def _read(self):
        with self._lock:
            yield self.conn

    # ----- memories -----------------------------------------------------
    def remember(self, memory: Memory) -> str:
        memory.validate()
        if not memory.id:
            memory.id = ulid()
        memory.updated_at = now_iso()
        row = memory.to_row()
        cols = ",".join(row.keys())
        ph = ",".join(f":{k}" for k in row)
        with self._tx() as c:
            c.execute(f"INSERT INTO memories ({cols}) VALUES ({ph})", row)
        return memory.id

    def get(self, memory_id: str) -> Memory | None:
        with self._read() as c:
            r = c.execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone()
        return Memory.from_row(r) if r else None

    def forget(self, memory_id: str) -> bool:
        with self._tx() as c:
            cur = c.execute("DELETE FROM memories WHERE id=?", (memory_id,))
        return cur.rowcount > 0

    def set_status(self, memory_id: str, status: str) -> None:
        with self._tx() as c:
            c.execute(
                "UPDATE memories SET status=?, updated_at=? WHERE id=?",
                (status, now_iso(), memory_id),
            )

    def list_memories(self, repo: str | None = None, status: str | None = None) -> list[Memory]:
        q = "SELECT * FROM memories WHERE 1=1"
        args: list = []
        if repo is not None:
            q += " AND repo=?"
            args.append(repo)
        if status is not None:
            q += " AND status=?"
            args.append(status)
        q += " ORDER BY created_at"
        with self._read() as c:
            return [Memory.from_row(r) for r in c.execute(q, args).fetchall()]

    def supersede(self, old_id: str, new_memory: Memory) -> str:
        """Mark old memory superseded and insert the replacement linked to it."""
        new_memory.supersedes = old_id
        new_id = self.remember(new_memory)
        self.set_status(old_id, "superseded")
        return new_id

    def recall(
        self,
        repo: str,
        query: str,
        limit: int = 20,
        statuses: tuple[str, ...] = ("approved", "unverified"),
    ) -> list[Memory]:
        """Full-text recall within a repo, falling back to LIKE if MATCH fails.

        Superseded/stale memories are excluded by default via ``statuses``.
        """
        match = _fts_query(query)
        status_ph = ",".join("?" for _ in statuses)
        if match:
            sql = (
                "SELECT m.* FROM memory_fts f JOIN memories m ON m.rowid=f.rowid "
                f"WHERE memory_fts MATCH ? AND m.repo=? AND m.status IN ({status_ph}) "
                "ORDER BY rank LIMIT ?"
            )
            try:
                with self._read() as c:
                    rows = c.execute(sql, [match, repo, *statuses, limit]).fetchall()
                return [Memory.from_row(r) for r in rows]
            except sqlite3.OperationalError:
                pass  # fall through to LIKE
        like = f"%{query.strip()}%"
        sql = (
            "SELECT * FROM memories "
            f"WHERE repo=? AND status IN ({status_ph}) AND (claim LIKE ? OR reason LIKE ?) "
            "ORDER BY created_at DESC LIMIT ?"
        )
        with self._read() as c:
            rows = c.execute(sql, [repo, *statuses, like, like, limit]).fetchall()
        return [Memory.from_row(r) for r in rows]

    # ----- receipts -----------------------------------------------------
    def open_receipt(self, repo: str) -> Receipt:
        """Return the current unsealed receipt for a repo, creating one if none."""
        with self._read() as c:
            r = c.execute(
                "SELECT * FROM receipts WHERE repo=? AND sealed_at IS NULL "
                "ORDER BY started_at DESC LIMIT 1",
                (repo,),
            ).fetchone()
        if r:
            return self._load_receipt(r["id"])
        rec = Receipt(id=ulid(), repo=repo)
        with self._tx() as c:
            c.execute(
                "INSERT INTO receipts (id, repo, started_at) VALUES (?,?,?)",
                (rec.id, rec.repo, rec.started_at),
            )
        return rec

    def log_recall(self, receipt_id: str, items: list[tuple[str, int]]) -> None:
        """Record which memory ids a recall returned, and their est tokens."""
        with self._tx() as c:
            for memory_id, toks in items:
                c.execute(
                    "INSERT OR IGNORE INTO recalled (receipt_id, memory_id, est_tokens) "
                    "VALUES (?,?,?)",
                    (receipt_id, memory_id, toks),
                )
            total = c.execute(
                "SELECT COALESCE(SUM(est_tokens),0) FROM recalled WHERE receipt_id=?",
                (receipt_id,),
            ).fetchone()[0]
            c.execute("UPDATE receipts SET est_tokens=? WHERE id=?", (total, receipt_id))

    def seal_receipt(
        self, receipt_id: str, commit_sha: str | None, test_command: str | None, exit_code: int
    ) -> Receipt:
        with self._tx() as c:
            c.execute(
                "UPDATE receipts SET commit_sha=?, test_command=?, exit_code=?, sealed_at=? "
                "WHERE id=?",
                (commit_sha, test_command, exit_code, now_iso(), receipt_id),
            )
        return self._load_receipt(receipt_id)

    def _load_receipt(self, receipt_id: str) -> Receipt:
        with self._read() as c:
            r = c.execute("SELECT * FROM receipts WHERE id=?", (receipt_id,)).fetchone()
            if not r:
                raise KeyError(receipt_id)
            recalled = [
                {"memory_id": x["memory_id"], "est_tokens": x["est_tokens"]}
                for x in c.execute(
                    "SELECT memory_id, est_tokens FROM recalled WHERE receipt_id=?", (receipt_id,)
                ).fetchall()
            ]
        d = dict(r)
        return Receipt(recalled=recalled, **d)

    def latest_receipt(self, repo: str | None = None) -> Receipt | None:
        q = "SELECT id FROM receipts"
        args: list = []
        if repo:
            q += " WHERE repo=?"
            args.append(repo)
        q += " ORDER BY started_at DESC LIMIT 1"
        with self._read() as c:
            r = c.execute(q, args).fetchone()
        return self._load_receipt(r["id"]) if r else None

    def all_receipts(self, repo: str | None = None) -> list[Receipt]:
        q = "SELECT id FROM receipts"
        args: list = []
        if repo:
            q += " WHERE repo=?"
            args.append(repo)
        q += " ORDER BY started_at"
        with self._read() as c:
            ids = [row["id"] for row in c.execute(q, args).fetchall()]
        return [self._load_receipt(i) for i in ids]

    def suspect_memories(self, receipt_id: str) -> list[str]:
        """Memory ids recalled in a receipt whose sealed test failed.

        'Suspect' is derived, never stored, so a correlation never corrupts a
        memory's real status.
        """
        with self._read() as c:
            r = c.execute(
                "SELECT exit_code FROM receipts WHERE id=?", (receipt_id,)
            ).fetchone()
            if not r or r["exit_code"] in (None, 0):
                return []
            return [
                x["memory_id"]
                for x in c.execute(
                    "SELECT memory_id FROM recalled WHERE receipt_id=?", (receipt_id,)
                ).fetchall()
            ]

    def memory_tally(self, repo: str | None = None) -> list[dict]:
        """Per-memory pass/fail counts across SEALED receipts.

        Correlation only, reported as counts so a human can judge. A memory
        that has been forgotten still appears (the receipt kept its id).
        """
        q = (
            "SELECT rc_.memory_id AS memory_id, "
            "  SUM(CASE WHEN r.exit_code <> 0 THEN 1 ELSE 0 END) AS failed_with, "
            "  SUM(CASE WHEN r.exit_code = 0 THEN 1 ELSE 0 END) AS passed_with "
            "FROM recalled rc_ JOIN receipts r ON r.id = rc_.receipt_id "
            "WHERE r.sealed_at IS NOT NULL AND r.exit_code IS NOT NULL"
        )
        args: list = []
        if repo:
            q += " AND r.repo = ?"
            args.append(repo)
        q += " GROUP BY rc_.memory_id ORDER BY failed_with DESC, passed_with DESC"
        with self._read() as c:
            rows = c.execute(q, args).fetchall()
        out: list[dict] = []
        for row in rows:
            m = self.get(row["memory_id"])
            out.append({
                "memory_id": row["memory_id"],
                "failed_with": row["failed_with"],
                "passed_with": row["passed_with"],
                "claim": m.claim if m else "(forgotten since)",
                "status": m.status if m else "gone",
            })
        return out

    def status_counts(self, repo: str | None = None) -> dict[str, int]:
        q = "SELECT status, COUNT(*) AS n FROM memories"
        args: list = []
        if repo:
            q += " WHERE repo = ?"
            args.append(repo)
        q += " GROUP BY status"
        with self._read() as c:
            return {r["status"]: r["n"] for r in c.execute(q, args).fetchall()}
