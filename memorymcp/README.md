# MemoryMCP

Memory with receipts for coding agents. Your agent remembers things about your
repo; MemoryMCP shows you **which memories it recalled, roughly what they cost,
and whether your tests passed afterwards**.

Most memory tools ask you to take it on faith that the memory helped. This one
prints a receipt.

```
MemoryMCP receipt  01MANQRP1RCCDZWZ9FXGFDE48C
----------------------------------------------------------------
  repo     /home/you/acme-api
  commit   7a43cc89e02f
  test     pytest -q
  result   FAIL (exit 1)

  recalled 3 memories  ~36 tokens

  [ok] always run tests before pushing                  12 tok
  [? ] the api server listens on port 5000              14 tok
  [! ] use python 3.10 for the build toolchain          10 tok

-- suspect -----------------------------------------------------
  3 memories were live when these tests failed.
  That is correlation, not cause. See the tally across runs:
    mm suspects
```

## Why it exists

Three things go wrong with agent memory, and all three are invisible today:

- **Stale instructions win over the code.** An agent reads a CLAUDE.md written
  six months ago and confidently repeats it.
- **Cost is unpredictable.** Background capture can quietly spend more tokens
  than the work itself.
- **You cannot tell whether a memory helped.** There is no feedback loop.

MemoryMCP's answer is not "trust our memory" -- it is "here is what was
returned, here is what it cost, here is what happened next".

## Install

```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[server]"
mm doctor
```

`mm doctor` checks Python, SQLite FTS5, the SDK, the store and your agent config,
and tells you exactly what is missing.

## 60-second demo

```bash
cd your-repo
mm import CLAUDE.md                 # existing notes become *unverified* memories
mm remember "the api listens on 5000" --reason "from server/index.ts"
mm recall "which port"              # what an agent would get back
mm test -- pytest                   # runs your tests, prints the receipt above
mm suspects                         # which memories were live when tests failed
mm status                           # what is approved vs awaiting review
```

## Wire it into an agent

Any MCP client over stdio. Copy `examples/mcp.json`:

```json
{
  "mcpServers": {
    "memorymcp": {
      "command": "memorymcp",
      "env": { "MEMORYMCP_REPO": "${workspaceFolder}" }
    }
  }
}
```

Tools: `remember`, `recall`, `forget`. Optional Claude Code hooks (prints the
receipt when a session ends) in `examples/claude-code-hooks.json`.

## How it works

```
coding agent --MCP (stdio)--> recall / remember / forget
                                   |
                  write gate -> SQLite + FTS5 -> token budget -> receipt log
                                   ^
             mm test -- pytest  (records the real exit code)
```

Two rules the whole design rests on:

1. **The agent is never trusted to report.** The server logs only what it
   *returned*; the exit code comes from `mm test` wrapping your real command.
2. **Nothing an agent writes is trusted until a human approves it.** Every write
   lands `unverified`. `mm approve` promotes it and writes a reviewable
   `.memory/<id>.md` you can commit and diff in a pull request.

Memory is treated as data, never as commands. Cited evidence (file, symbol,
dependency) is checked by reading files and matching strings -- nothing from a
memory is ever executed. Secrets are stripped before anything is stored.

## What it does not do

Worth saying plainly:

- It reports **what was recalled**, not what the agent actually used. A server
  only knows what it returned.
- A failed test marks recalled memories **suspect, not guilty**. `mm suspects`
  shows pass/fail counts and lets you judge; it never flags a memory as the
  cause.
- It **cannot stop an agent ignoring or misreading a memory.** Grounding reduces
  hallucination; it does not remove it.
- It makes **no LLM calls**. Recall is SQLite FTS5. Local embeddings are a
  deferred option, not a dependency.
- MCP does not enlarge a context window. The goal is to search a long history
  and return ~8k tokens of it.

## Benchmark

`tests/bench/` compares five arms -- no memory, instruction file, instruction
file plus a "code wins" line, plain retrieval, and MemoryMCP -- across changed
decisions, moved code, unanswerable questions and poisoned memories.

**No results are published yet.** Eight seed tasks ship; the target is 40+. See
`tests/bench/README.md`. Run it yourself before believing anyone's numbers,
including these.

## Tests

```bash
python -m unittest discover -s tests -t .    # zero third-party deps
pytest -q                                    # same suite
```

## Status

Early. Single-user and local. Team sharing (memories reviewed in pull requests,
CI gate via `mm check`) is implemented behind `mm sync` / `mm check`; a hosted
service is not built and will not be until a team asks for it.

MIT licensed -- set your name in `LICENSE` before publishing.
