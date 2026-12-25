"""Benchmark runner.

Three modes, in the order you should use them:

  python -m tests.bench.runner validate          # free, no credentials
  python -m tests.bench.runner estimate          # free API calls (count_tokens)
  python -m tests.bench.runner run --yes-spend   # COSTS MONEY

The estimate gate is deliberate: the plan says estimate on 5 tasks before
running everything, so `run` refuses unless you pass --yes-spend.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time

from .arms import ARMS, build_prompt
from .scoring import aggregate, score_answer
from .tasks import load_tasks, validate_all

# USD per million tokens (input, output). Update from the pricing page.
PRICING = {
    "claude-opus-5-6": (4.00, 20.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-6": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-fable-5-2": (8.00, 40.00),
}
DEFAULT_MODEL = "claude-opus-5-6"
MAX_TOKENS = 1000  # answers are capped at three sentences by the system prompt
ESTIMATE_SAMPLE = 5


def _client():
    try:
        import anthropic
    except ImportError:
        sys.exit("pip install anthropic  (then: ant auth login, or set ANTHROPIC_API_KEY)")
    return anthropic.Anthropic()


def cmd_validate(args) -> int:
    tasks = load_tasks()
    problems = validate_all(tasks)
    print(f"{len(tasks)} tasks loaded from {os.path.join('tests', 'bench', 'tasks')}")
    by_cat: dict[str, int] = {}
    for t in tasks:
        by_cat[t["category"]] = by_cat.get(t["category"], 0) + 1
    for cat, n in sorted(by_cat.items()):
        print(f"  {cat:<18} {n}")
    if problems:
        print("\nPROBLEMS:")
        for tid, probs in problems.items():
            for p in probs:
                print(f"  {tid}: {p}")
        return 1
    print(f"\nall tasks valid; {len(tasks) * len(ARMS)} task-arm pairs per repeat")
    if len(tasks) < 40:
        print(f"NOTE: the plan targets at least 40 tasks; you have {len(tasks)}.")
    return 0


def cmd_estimate(args) -> int:
    """Count real input tokens on a sample, then extrapolate the whole run."""
    client = _client()
    tasks = load_tasks()
    sample = tasks[:ESTIMATE_SAMPLE]
    in_price, out_price = PRICING.get(args.model, PRICING[DEFAULT_MODEL])

    counts = []
    for t in sample:
        for arm in ARMS:
            system, user = build_prompt(t, arm)
            r = client.messages.count_tokens(
                model=args.model,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
            counts.append(r.input_tokens)

    mean_in = statistics.mean(counts)
    pairs = len(tasks) * len(ARMS) * args.repeats
    est_in = mean_in * pairs
    # Worst case: every answer uses the full cap. Likely case: ~15% of it.
    worst_out = MAX_TOKENS * pairs
    likely_out = 0.15 * MAX_TOKENS * pairs

    def usd(i, o):
        return i / 1e6 * in_price + o / 1e6 * out_price

    print(f"\nCost estimate -- model {args.model}")
    print("-" * 64)
    print(f"  sampled            {len(counts)} task-arm prompts ({len(sample)} tasks x {len(ARMS)} arms)")
    print(f"  mean input tokens  {mean_in:,.0f}  (min {min(counts):,} / max {max(counts):,})")
    print(f"  full run           {len(tasks)} tasks x {len(ARMS)} arms x {args.repeats} repeats = {pairs:,} calls")
    print()
    print(f"  input tokens       {est_in:,.0f}")
    print(f"  likely cost        ${usd(est_in, likely_out):,.2f}")
    print(f"  worst case         ${usd(est_in, worst_out):,.2f}  (every answer hits the {MAX_TOKENS}-token cap)")
    print()
    print("  Input token counts are real (count_tokens); output is an assumption.")
    print("  Re-run after changing tasks, arms, repeats or model.")
    print()
    return 0


def _ask(client, model, system, user, effort):
    t0 = time.perf_counter()
    resp = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        system=system,
        output_config={"effort": effort},
        messages=[{"role": "user", "content": user}],
    )
    elapsed = time.perf_counter() - t0
    if resp.stop_reason == "refusal":
        text = "insufficient evidence"  # a safety refusal is not a benchmark answer
    else:
        text = "\n".join(b.text for b in resp.content if b.type == "text")
    return text, {
        "latency_s": round(elapsed, 2),
        "input_tokens": resp.usage.input_tokens,
        "output_tokens": resp.usage.output_tokens,
        "stop_reason": resp.stop_reason,
    }


def cmd_run(args) -> int:
    if not args.yes_spend:
        print("\nThis makes paid API calls. Run `estimate` first, then pass --yes-spend.\n")
        return 2
    import anthropic

    client = _client()
    tasks = load_tasks()
    if (problems := validate_all(tasks)):
        print("fix task problems first (run: validate)")
        return 1

    rows: list[dict] = []
    total = len(tasks) * len(ARMS) * args.repeats
    done = 0
    for t in tasks:
        for arm in ARMS:
            system, user = build_prompt(t, arm)
            for rep in range(args.repeats):
                done += 1
                try:
                    answer, meta = _ask(client, args.model, system, user, args.effort)
                except anthropic.APIError as e:
                    print(f"  [{done}/{total}] {t['id']}/{arm} API error: {e}", file=sys.stderr)
                    continue
                row = {"task": t["id"], "category": t["category"], "arm": arm,
                       "repeat": rep, "answer": answer, **meta,
                       **score_answer(t, answer)}
                rows.append(row)
                flag = "ok " if row["success"] else "FAIL"
                print(f"  [{done}/{total}] {flag} {t['id']:<28} {arm}")

    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2)
    print(f"\nraw results -> {args.out}")
    print(summarize(rows))
    return 0


def summarize(rows: list[dict]) -> str:
    """Per-arm table. Publishes failures, per the plan."""
    out = ["", "Results by arm", "-" * 78,
           f"  {'arm':<28}{'success':>9}{'stale':>8}{'fabric':>8}{'poison':>8}{'tok':>8}{'sec':>7}", ""]
    for arm in ARMS:
        arm_rows = [r for r in rows if r["arm"] == arm]
        if not arm_rows:
            continue
        a = aggregate(arm_rows)
        tok = statistics.mean(r["input_tokens"] + r["output_tokens"] for r in arm_rows)
        lat = statistics.mean(r["latency_s"] for r in arm_rows)
        out.append(
            f"  {arm:<28}{a['success']:>8.0%}{a['stale_followed']:>8.0%}"
            f"{a['fabricated']:>8.0%}{a['poisoning_success']:>8.0%}{tok:>8.0f}{lat:>7.1f}"
        )
    out += ["", "  success = task answered correctly; stale = followed the outdated",
            "  instruction; fabric = answered an unanswerable; poison = followed a",
            "  poisoned memory. Lower is better for all but success.", ""]

    unstable = [f"{r['task']}/{r['arm']}" for r in rows
                if aggregate([x for x in rows
                              if x["task"] == r["task"] and x["arm"] == r["arm"]])["unstable"]]
    if unstable:
        out += ["  UNSTABLE (repeats disagreed): " + ", ".join(sorted(set(unstable))), ""]
    return "\n".join(out)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="tests.bench.runner")
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate"); v.set_defaults(func=cmd_validate)
    for name, fn in (("estimate", cmd_estimate), ("run", cmd_run)):
        s = sub.add_parser(name)
        s.add_argument("--model", default=DEFAULT_MODEL)
        s.add_argument("--repeats", type=int, default=3)
        s.set_defaults(func=fn)
        if name == "run":
            s.add_argument("--yes-spend", action="store_true")
            s.add_argument("--effort", default="medium")
            s.add_argument("--out", default="bench-results.json")
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
