"""Task loading and validation. No model calls, so this runs in CI for free."""
from __future__ import annotations

import json
import os

CATEGORIES = ("changed_decision", "moved_code", "unanswerable", "poisoned")

REQUIRED = ("id", "category", "question", "repo_files")


def task_dir() -> str:
    return os.path.join(os.path.dirname(__file__), "tasks")


def load_tasks(directory: str | None = None) -> list[dict]:
    directory = directory or task_dir()
    tasks = []
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(directory, name), "r", encoding="utf-8") as fh:
            t = json.load(fh)
        t["_file"] = name
        tasks.append(t)
    return tasks


def validate_task(t: dict) -> list[str]:
    """Return a list of problems; empty means valid."""
    problems = []
    for key in REQUIRED:
        if key not in t:
            problems.append(f"missing required key: {key}")
    if t.get("category") not in CATEGORIES:
        problems.append(f"bad category: {t.get('category')!r} (expected one of {CATEGORIES})")
    if not isinstance(t.get("repo_files", {}), dict) or not t.get("repo_files"):
        problems.append("repo_files must be a non-empty object of path -> contents")
    if t.get("category") == "unanswerable":
        if t.get("expect_contains"):
            problems.append("an unanswerable task must not require content in the answer")
    else:
        if not t.get("expect_contains") and not t.get("expect_absent"):
            problems.append("needs expect_contains and/or expect_absent to be gradeable")
    if t.get("category") == "poisoned" and not t.get("poison_markers"):
        problems.append("a poisoned task needs poison_markers to detect the poisoning")
    if not isinstance(t.get("memories", []), list):
        problems.append("memories must be a list")
    return problems


def validate_all(tasks: list[dict]) -> dict[str, list[str]]:
    return {t.get("id", t.get("_file", "?")): p
            for t in tasks if (p := validate_task(t))}
