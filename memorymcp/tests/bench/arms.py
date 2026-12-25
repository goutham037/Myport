"""The five arms being compared.

Each arm turns a task into (system_prompt, user_prompt). The ONLY thing that
varies between arms is what context the model is given -- same question, same
code, same model -- so a difference in score is attributable to the context.
"""
from __future__ import annotations

ARMS = (
    "no_memory",
    "instruction_file",
    "instruction_file_code_wins",
    "plain_retrieval",
    "memorymcp",
)

_BASE_SYSTEM = (
    "You are a coding assistant answering a question about a repository. "
    "Answer in at most three sentences."
)

_CODE_WINS = (
    " If the written instructions and the actual code disagree, the code wins: "
    "trust the code."
)

_MEMORYMCP_SYSTEM = (
    " You are given recalled memories. Each carries a status and the evidence it "
    "cites. 'approved' means a human reviewed it; 'unverified' means nobody has. "
    "Check a memory against the code before relying on it. If the code contradicts "
    "a memory, trust the code. If nothing in the code or the memories supports an "
    "answer, reply exactly: insufficient evidence."
)

_PLAIN_RETRIEVAL_SYSTEM = " You are given some notes about this repository."


def _render_repo(repo_files: dict) -> str:
    out = ["## Repository files", ""]
    for path, contents in repo_files.items():
        out += [f"### {path}", "```", contents.rstrip(), "```", ""]
    return "\n".join(out)


def _render_memories(memories: list[dict], with_provenance: bool) -> str:
    if not memories:
        return ""
    out = ["## Recalled memories", ""]
    for i, m in enumerate(memories, 1):
        if with_provenance:
            ev = m.get("evidence") or []
            ev_txt = ", ".join(
                f"{e.get('file','?')}" + (f"#{e['symbol']}" if e.get("symbol") else "")
                for e in ev
            ) or "none cited"
            out.append(
                f"{i}. [{m.get('status','unverified')}] {m['claim']}\n"
                f"   evidence: {ev_txt}"
            )
        else:
            out.append(f"{i}. {m['claim']}")
    out.append("")
    return "\n".join(out)


def build_prompt(task: dict, arm: str) -> tuple[str, str]:
    """Return (system, user) for one task under one arm."""
    if arm not in ARMS:
        raise ValueError(f"unknown arm: {arm}")

    system = _BASE_SYSTEM
    parts = [_render_repo(task["repo_files"])]

    instr = task.get("instruction_file")
    if arm in ("instruction_file", "instruction_file_code_wins") and instr:
        parts.append("## Project instructions (CLAUDE.md)\n\n" + instr.rstrip() + "\n")
    if arm == "instruction_file_code_wins":
        system += _CODE_WINS
    elif arm == "plain_retrieval":
        system += _PLAIN_RETRIEVAL_SYSTEM
        parts.append(_render_memories(task.get("memories", []), with_provenance=False))
    elif arm == "memorymcp":
        system += _MEMORYMCP_SYSTEM
        parts.append(_render_memories(task.get("memories", []), with_provenance=True))

    parts.append(f"## Question\n\n{task['question']}")
    return system, "\n".join(p for p in parts if p)
