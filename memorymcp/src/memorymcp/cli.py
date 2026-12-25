"""The `mm` CLI: the deterministic, agent-independent side of MemoryMCP.

Commands:
  mm remember <claim> [--reason R] [--type T]
  mm recall <query> [--budget N]
  mm forget <id>
  mm approve <id>            # unverified/stale -> approved, write .memory/ file
  mm test -- <command...>    # run command, record exit code, seal receipt
  mm receipt [--json]        # show the latest receipt
  mm suspects [--json]       # per-memory pass/fail tally across receipts
  mm status [--json]         # memories by status, receipt count
  mm doctor                  # check the install end to end
  mm hook <event>            # agent hook adapter (see examples/)
  mm export [--out DIR]      # dump memories to .memory/ files + receipts.json
  mm import <file>           # CLAUDE.md / AGENTS.md -> unverified memories
  mm sync                    # rebuild the SQLite index from .memory/ (v2)
  mm check                   # validate .memory/ files + evidence (v2 CI gate)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

from . import DEFAULT_RECALL_BUDGET
from .evidence import verify
from .files import read_dir, write_memory
from .importers import import_file
from .render import render_receipt, render_status, render_suspects
from .service import Service
from .store import Store


def repo_root(start: str | None = None) -> str:
    start = start or os.getcwd()
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=start, capture_output=True, text=True, timeout=10,
        )
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return os.path.abspath(start)


def git_head(root: str) -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root, capture_output=True, text=True, timeout=10,
        )
        if out.returncode == 0:
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def memory_dir(root: str) -> str:
    return os.path.join(root, ".memory")


def db_path(root: str) -> str:
    env = os.environ.get("MEMORYMCP_DB")
    if env:
        return env
    d = memory_dir(root)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "index.db")


def _store(root: str) -> Store:
    return Store(db_path(root))


def _print(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def _receipt_memories(store, receipt) -> dict:
    return {i["memory_id"]: store.get(i["memory_id"]) for i in receipt.recalled}


def cmd_remember(args, root, store):
    svc = Service(store)
    res = svc.remember(root, args.claim, reason=args.reason, type=args.type)
    _print(res)
    return 0


def cmd_recall(args, root, store):
    svc = Service(store)
    _print(svc.recall(root, args.query, budget=args.budget))
    return 0


def cmd_forget(args, root, store):
    _print({"forgotten": store.forget(args.id)})
    return 0


def cmd_approve(args, root, store):
    m = store.get(args.id)
    if not m:
        _print({"error": f"no memory {args.id}"})
        return 1
    store.set_status(args.id, "approved")
    m = store.get(args.id)
    path = write_memory(memory_dir(root), m)
    _print({"approved": args.id, "file": os.path.relpath(path, root)})
    return 0


def cmd_test(args, root, store):
    if not args.command:
        _print({"error": "usage: mm test -- <command...>"})
        return 2
    receipt = store.open_receipt(root)
    proc = subprocess.run(args.command, cwd=root)
    sealed = store.seal_receipt(
        receipt.id, git_head(root), " ".join(args.command), proc.returncode
    )
    if getattr(args, "json", False):
        _print({
            "receipt_id": sealed.id,
            "commit": sealed.commit_sha,
            "exit_code": sealed.exit_code,
            "recalled": len(sealed.recalled),
            "est_tokens": sealed.est_tokens,
            "suspect_memories": store.suspect_memories(sealed.id),
        })
    else:
        print(render_receipt(sealed, _receipt_memories(store, sealed)))
    return proc.returncode


def cmd_receipt(args, root, store):
    r = store.latest_receipt(root)
    if not r:
        if args.json:
            _print({"error": "no receipts yet"})
        else:
            print("\nNo receipts yet. Run your tests through mm:\n"
                  "  mm test -- pytest\n")
        return 1
    if args.json:
        _print({
            "receipt_id": r.id, "commit": r.commit_sha, "test_command": r.test_command,
            "exit_code": r.exit_code, "est_tokens": r.est_tokens,
            "sealed": r.sealed, "recalled": r.recalled,
        })
    else:
        print(render_receipt(r, _receipt_memories(store, r)))
    return 0


def cmd_suspects(args, root, store):
    rows = store.memory_tally(root)
    if args.json:
        _print(rows)
    else:
        print(render_suspects(rows))
    return 0


def cmd_status(args, root, store):
    counts = store.status_counts(root)
    receipts = store.all_receipts(root)
    if args.json:
        _print({"counts": counts, "receipts": len(receipts)})
    else:
        print(render_status(counts, len(receipts), store.latest_receipt(root)))
    return 0


def cmd_doctor(args, root, store):
    """Check the install end to end. Install friction is the main thing that
    stops someone trying this, so make the failure mode legible."""
    import sqlite3
    import sys as _sys

    checks: list[tuple[str, bool, str]] = []

    ok_py = _sys.version_info >= (3, 11)
    checks.append(("python >= 3.11", ok_py, _sys.version.split()[0]))

    try:
        c = sqlite3.connect(":memory:")
        c.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        c.close()
        checks.append(("sqlite FTS5", True, "available"))
    except Exception as e:  # noqa: BLE001
        checks.append(("sqlite FTS5", False, f"missing: {e}"))

    try:
        import mcp  # noqa: F401
        checks.append(("mcp SDK (server)", True, "installed"))
    except Exception:  # noqa: BLE001
        checks.append(("mcp SDK (server)", False, 'not installed -- pip install -e ".[server]"'))

    try:
        store.status_counts(root)
        checks.append(("memory store", True, db_path(root)))
    except Exception as e:  # noqa: BLE001
        checks.append(("memory store", False, str(e)))

    in_git = os.path.isdir(os.path.join(root, ".git"))
    checks.append(("git repo", in_git, root if in_git else f"{root} (not a git repo; receipts will have no commit)"))

    configs = [".mcp.json", os.path.join(".cursor", "mcp.json")]
    found = [c for c in configs if os.path.exists(os.path.join(root, c))]
    checks.append(("agent MCP config", bool(found), ", ".join(found) if found else "none found (see README)"))

    print("\nMemoryMCP doctor")
    print("-" * 64)
    essential_ok = True
    for name, ok, detail in checks:
        mark = "[ok]" if ok else "[!!]"
        print(f"  {mark} {name:<20} {detail}")
        if not ok and name in ("python >= 3.11", "sqlite FTS5", "memory store"):
            essential_ok = False
    print()
    print("  ready" if essential_ok else "  NOT ready -- fix the [!!] essentials above")
    print()
    return 0 if essential_ok else 1


def cmd_export(args, root, store):
    out_dir = args.out or memory_dir(root)
    written = [os.path.relpath(write_memory(out_dir, m), root) for m in store.list_memories(root)]
    receipts = [
        {
            "id": r.id, "commit": r.commit_sha, "test_command": r.test_command,
            "exit_code": r.exit_code, "est_tokens": r.est_tokens, "recalled": r.recalled,
        }
        for r in store.all_receipts(root)
    ]
    with open(os.path.join(out_dir, "receipts.json"), "w", encoding="utf-8") as fh:
        json.dump(receipts, fh, indent=2)
    _print({"exported": len(written), "dir": os.path.relpath(out_dir, root)})
    return 0


def cmd_import(args, root, store):
    mems = import_file(args.file, root)
    for m in mems:
        store.remember(m)
    _print({"imported": len(mems), "status": "unverified", "source": mems[0].source if mems else None})
    return 0


def cmd_sync(args, root, store):
    """Rebuild the SQLite index from .memory/ files (v2)."""
    files = read_dir(memory_dir(root))
    existing = {m.id for m in store.list_memories()}
    added = 0
    for m in files:
        if m.id not in existing:
            store.remember(m)
            added += 1
    _print({"files": len(files), "added_to_index": added})
    return 0


def cmd_check(args, root, store):
    """CI gate: every committed memory must still have holding evidence and
    no conflicting duplicates."""
    files = read_dir(memory_dir(root))
    problems = []
    seen_claims: dict[str, str] = {}
    for m in files:
        v = verify(m.evidence, root)
        if v["status"] == "stale":
            problems.append({"id": m.id, "problem": "stale evidence", "detail": v["message"]})
        key = m.claim.strip().lower()
        if key in seen_claims and not m.supersedes:
            problems.append({"id": m.id, "problem": "duplicate claim", "conflicts_with": seen_claims[key]})
        seen_claims.setdefault(key, m.id)
    _print({"checked": len(files), "problems": problems})
    return 1 if problems else 0


def cmd_hook(args, root, store):
    """Agent hook adapter (optional; Claude Code today).

    Honest scope: hooks give session boundaries and visibility. They do NOT
    give test results -- those still come from `mm test`, because that is the
    only way to record a real exit code.

    Reads (and ignores) any JSON the agent sends on stdin; hooks must stay
    quiet and must never fail the agent, so errors exit 0.
    """
    try:
        if not sys.stdin.isatty():
            sys.stdin.read()
    except Exception:  # noqa: BLE001
        pass

    try:
        if args.event == "session-start":
            store.open_receipt(root)  # ensure a receipt exists for this session
        elif args.event == "session-end":
            r = store.latest_receipt(root)
            if r and r.recalled:
                print(render_receipt(r, _receipt_memories(store, r)))
    except Exception as e:  # noqa: BLE001
        print(f"memorymcp hook: {e}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="mm", description="MemoryMCP local CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("remember"); s.add_argument("claim"); s.add_argument("--reason"); s.add_argument("--type", default="fact"); s.set_defaults(func=cmd_remember)
    s = sub.add_parser("recall"); s.add_argument("query"); s.add_argument("--budget", type=int, default=DEFAULT_RECALL_BUDGET); s.add_argument("--json", action="store_true", help="already JSON; accepted for scripting"); s.set_defaults(func=cmd_recall)
    s = sub.add_parser("forget"); s.add_argument("id"); s.set_defaults(func=cmd_forget)
    s = sub.add_parser("approve"); s.add_argument("id"); s.set_defaults(func=cmd_approve)
    s = sub.add_parser("test"); s.add_argument("command", nargs=argparse.REMAINDER); s.add_argument("--json", action="store_true"); s.set_defaults(func=cmd_test)
    s = sub.add_parser("receipt"); s.add_argument("--json", action="store_true"); s.set_defaults(func=cmd_receipt)
    s = sub.add_parser("suspects"); s.add_argument("--json", action="store_true"); s.set_defaults(func=cmd_suspects)
    s = sub.add_parser("status"); s.add_argument("--json", action="store_true"); s.set_defaults(func=cmd_status)
    s = sub.add_parser("doctor"); s.set_defaults(func=cmd_doctor)
    s = sub.add_parser("hook"); s.add_argument("event", choices=["session-start", "session-end"]); s.set_defaults(func=cmd_hook)
    s = sub.add_parser("export"); s.add_argument("--out"); s.set_defaults(func=cmd_export)
    s = sub.add_parser("import"); s.add_argument("file"); s.set_defaults(func=cmd_import)
    s = sub.add_parser("sync"); s.set_defaults(func=cmd_sync)
    s = sub.add_parser("check"); s.set_defaults(func=cmd_check)
    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(argv)
    # `mm test -- cmd` leaves a leading "--" in REMAINDER; drop it.
    if getattr(args, "command", None) and args.command and args.command[0] == "--":
        args.command = args.command[1:]
    root = repo_root()
    store = _store(root)
    try:
        return args.func(args, root, store)
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
