"""Human-readable rendering. The receipt is the product, so it has to read well.

Deliberately ASCII-only: a UnicodeEncodeError on a Windows console during a
60-second demo is fatal, and no glyph is worth that risk.
"""
from __future__ import annotations

from .models import Memory, Receipt

_STATUS_MARK = {
    "approved": "[ok]",
    "unverified": "[? ]",
    "stale": "[! ]",
    "superseded": "[x ]",
}


def _short(text: str, width: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= width else text[: width - 1] + "~"


def _rule(label: str = "", width: int = 64) -> str:
    if not label:
        return "-" * width
    return f"-- {label} " + "-" * max(0, width - len(label) - 4)


def render_receipt(receipt: Receipt, memories: dict[str, Memory | None]) -> str:
    """Render one sealed (or open) receipt."""
    if receipt.exit_code is None:
        result = "OPEN (no test run yet -- seal it with: mm test -- <command>)"
    elif receipt.exit_code == 0:
        result = "PASS (exit 0)"
    else:
        result = f"FAIL (exit {receipt.exit_code})"

    lines = [
        "",
        f"MemoryMCP receipt  {receipt.id}",
        _rule(),
        f"  repo     {receipt.repo}",
        f"  commit   {(receipt.commit_sha or '-')[:12]}",
        f"  test     {receipt.test_command or '-'}",
        f"  result   {result}",
        "",
        f"  recalled {len(receipt.recalled)} memories  ~{receipt.est_tokens} tokens",
        "",
    ]

    if not receipt.recalled:
        lines.append("  (nothing was recalled in this session)")
    else:
        for item in receipt.recalled:
            m = memories.get(item["memory_id"])
            mark = _STATUS_MARK.get(m.status, "[  ]") if m else "[gone]"
            claim = _short(m.claim, 44) if m else "(forgotten since)"
            lines.append(f"  {mark} {claim:<45} {item['est_tokens']:>5} tok")

    lines.append("")
    if receipt.exit_code not in (None, 0) and receipt.recalled:
        n = len(receipt.recalled)
        lines += [
            _rule("suspect"),
            f"  {n} memor{'y was' if n == 1 else 'ies were'} live when these tests failed.",
            "  That is correlation, not cause. See the tally across runs:",
            "    mm suspects",
            "",
        ]
    return "\n".join(lines)


def render_suspects(rows: list[dict]) -> str:
    """Render the per-memory pass/fail tally. Honest correlation reporting:
    we show the counts and let the human judge, we never flag a memory bad."""
    lines = ["", "Memory tally across sealed receipts", _rule(),
             f"  {'failed':>6} {'passed':>6}  memory", ""]
    if not rows:
        lines.append("  (no sealed receipts yet -- run: mm test -- <command>)")
        lines.append("")
        return "\n".join(lines)

    for r in rows:
        lines.append(
            f"  {r['failed_with']:>6} {r['passed_with']:>6}  "
            f"{_STATUS_MARK.get(r['status'], '[  ]')} {_short(r['claim'], 40)}"
        )
    lines += [
        "",
        "  'failed' = sealed receipts where this memory was recalled and the",
        "  test failed. A high count is a hint to re-check the memory, not",
        "  proof it caused anything.",
        "",
    ]
    return "\n".join(lines)


def render_status(counts: dict[str, int], total_receipts: int, last: Receipt | None) -> str:
    lines = ["", "MemoryMCP status", _rule()]
    for st in ("approved", "unverified", "stale", "superseded"):
        lines.append(f"  {_STATUS_MARK[st]} {st:<12} {counts.get(st, 0):>4}")
    lines += ["", f"  receipts       {total_receipts:>4}"]
    if last:
        res = "open" if last.exit_code is None else (
            "pass" if last.exit_code == 0 else f"fail({last.exit_code})")
        lines.append(f"  last receipt   {res}  {last.id}")
    lines.append("")
    if counts.get("unverified"):
        lines += [
            f"  {counts['unverified']} unverified memor"
            f"{'y' if counts['unverified'] == 1 else 'ies'} "
            "awaiting review -- approve with: mm approve <id>",
            "",
        ]
    return "\n".join(lines)
