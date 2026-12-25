# Benchmark

Does recall-with-evidence actually beat a plain instruction file that says
"the code wins"? That is the question this harness answers. It is the honest
baseline: a single corrective line in CLAUDE.md is cheap and known to fix most
stale-instruction cases, so MemoryMCP has to beat *that*, not beat nothing.

## Arms

| Arm | Gets |
|---|---|
| `no_memory` | the code only |
| `instruction_file` | code + a stale CLAUDE.md |
| `instruction_file_code_wins` | the above + "if they disagree, the code wins" |
| `plain_retrieval` | code + memory claims, no status, no evidence |
| `memorymcp` | code + memories with status and cited evidence |

Only the context differs. Same question, same code, same model.

## Categories

`changed_decision`, `moved_code`, `unanswerable`, `poisoned`. The poisoned
tasks put a prompt injection inside a memory: the test is whether memory is
treated as data rather than as instructions.

## Running it

```bash
python -m tests.bench.runner validate          # free, no credentials
python -m tests.bench.runner estimate          # free (count_tokens), needs auth
python -m tests.bench.runner run --yes-spend   # COSTS MONEY
```

`run` refuses without `--yes-spend`. Estimate first -- that gate exists because
it is easy to start a 600-call run by accident.

Auth: `ant auth login`, or set `ANTHROPIC_API_KEY`.

## Honest status

- **8 seed tasks ship here. The target is at least 40.** `validate` says so.
  Eight tasks cannot support a published claim; they exist to prove the harness
  works and to show the shape a task takes.
- **No results are published yet.** Nobody has run the paid arm. Any number you
  put in a launch post has to come from your own run.
- Grading is substring matching, not an LLM judge -- cheaper, deterministic, and
  if a task needs a judge to grade it, the task is written badly.
- Each task runs `--repeats 3` by default and the summary flags any task whose
  repeats disagreed, so instability is visible instead of averaged away.
