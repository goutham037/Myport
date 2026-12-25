import type { ReactNode } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { Link } from "wouter";
import { ArrowLeft, Github, Receipt, ShieldCheck, Database, GitPullRequest, Bug } from "lucide-react";
import { PageLayout } from "@/components/site/PageLayout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { usePageMeta } from "@/hooks/usePageMeta";
import { easeOutExpo, listStagger, lineItem } from "@/lib/motion";

const REPO = "https://github.com/goutham037/memorymcp";

/** Inline code span, matching the one used in the hero copy. */
function C({ children }: { children: ReactNode }) {
  return (
    <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[0.85em] text-slate-700">
      {children}
    </code>
  );
}

const RECEIPT = `MemoryMCP receipt  01MANQRP1RCC…
────────────────────────────────────
  repo     ~/acme-api
  commit   7a43cc89e02f
  test     pytest -q
  result   FAIL (exit 1)

  recalled 3 memories  ~36 tokens

  [ok] always run tests before pushing
  [? ] the api listens on port 5000
  [! ] use python 3.10 for the build

── suspect ─────────────────────────
  3 memories were live when these
  tests failed. That is correlation,
  not cause.
      → mm suspects`;

const STEPS = [
  {
    n: "01",
    title: "Recall is logged, not trusted",
    body: "The MCP server answers recall over stdio and writes down exactly which memory ids it returned and their estimated token cost. It never claims the agent used them — a server only knows what it handed over.",
  },
  {
    n: "02",
    title: "Evidence is checked, never executed",
    body: "Each memory cites a file, symbol or dependency. Verification reads files and matches strings. Nothing from a memory ever reaches a shell, eval or import, and a test asserts that a malicious payload stays inert.",
  },
  {
    n: "03",
    title: "The exit code comes from a wrapper",
    body: (
      <>
        <C>mm test -- pytest</C> runs your real command and records the actual exit code against
        the current commit. That is the one number an agent can neither forget nor misreport.
      </>
    ),
  },
  {
    n: "04",
    title: "Correlation stays correlation",
    body: (
      <>
        A failed run marks the recalled memories suspect — a derived flag, never stored.{" "}
        <C>mm suspects</C> shows pass/fail counts per memory across runs so a human judges,
        instead of the tool declaring a cause.
      </>
    ),
  },
];

const DECISIONS = [
  {
    icon: ShieldCheck,
    title: "Nothing an agent writes is trusted",
    body: (
      <>
        Every write lands <C>unverified</C>, because the server cannot tell where an agent's text
        came from. <C>mm approve</C> promotes it and emits a reviewable{" "}
        <C>.memory/&lt;id&gt;.md</C> that gets diffed in a pull request like any other code.
      </>
    ),
  },
  {
    icon: Database,
    title: "SQLite + FTS5, zero LLM calls",
    body: "Recall is full-text search on a local database. No background capture, no embedding service, no API spend. The core ships with no third-party dependencies at all — the test suite runs on a bare interpreter.",
  },
  {
    icon: GitPullRequest,
    title: "The on-disk format was frozen first",
    body: "Memory files use the shape team sharing will need, locked before any sharing existed. It cost nothing on day one and removes a migration when memories start living in git.",
  },
];

const BUGS = [
  {
    title: "SQLite across threads",
    body: "MCP hosts dispatch tool handlers on worker threads, so a connection opened on the main thread raised ProgrammingError on the first real call. Unit tests never caught it — only driving the server through an actual MCP client did.",
  },
  {
    title: "A foreign key that blocked forgetting",
    body: "Receipts referenced memories, so deleting a memory a receipt had recalled was refused. The fix was conceptual, not technical: a receipt is an immutable record of what was returned at the time, so it keeps the id and drops the constraint.",
  },
];

export default function MemoryMcpPage() {
  usePageMeta(
    "MemoryMCP — Memory with Receipts for Coding Agents | Sharan Goutham",
    "An MCP server that logs which memories an agent recalled, what they cost, and whether the tests passed afterwards. Python, SQLite, FTS5, no LLM calls."
  );
  const reduce = useReducedMotion();

  return (
    <PageLayout>
      <div className="mx-auto max-w-4xl px-4 pt-10">
        <Link href="/#projects">
          <span className="inline-flex items-center gap-1.5 text-sm text-slate-500 transition-colors hover:text-slate-900">
            <ArrowLeft className="h-4 w-4" />
            Back to projects
          </span>
        </Link>
      </div>

      {/* hero */}
      <motion.section
        className="mx-auto max-w-4xl px-4 pb-12 pt-8"
        initial={reduce ? false : { opacity: 0, y: 20 }}
        animate={reduce ? undefined : { opacity: 1, y: 0 }}
        transition={{ duration: 0.55, ease: easeOutExpo }}
      >
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <Badge variant="secondary" className="font-mono text-xs">Open source</Badge>
          <Badge variant="secondary" className="font-mono text-xs">MCP server</Badge>
          <Badge variant="secondary" className="font-mono text-xs">Python · SQLite</Badge>
        </div>
        <h1 className="font-sora text-4xl font-semibold tracking-tight text-slate-900 md:text-5xl">
          MemoryMCP — Memory with Receipts
        </h1>
        <p className="mt-5 max-w-2xl text-lg leading-relaxed text-slate-600">
          Coding agents accumulate memory about a repo, and nobody can tell whether any of it
          helps. MemoryMCP is an MCP server that answers <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[0.85em]">recall</code> and then
          prints a receipt: which memories went out, roughly what they cost, and whether the
          tests passed afterwards.
        </p>
        <div className="mt-8">
          <Button asChild size="lg" className="rounded-xl shadow-sm shadow-primary/10">
            <a href={REPO} target="_blank" rel="noopener noreferrer">
              <Github className="mr-2 h-4 w-4" />
              GitHub
            </a>
          </Button>
        </div>
      </motion.section>

      {/* the receipt */}
      <section className="pb-16">
        <div className="mx-auto max-w-4xl px-4">
          <p className="mb-2 font-mono text-xs font-medium uppercase tracking-widest text-slate-400">
            The artifact
          </p>
          <h2 className="mb-6 font-sora text-2xl font-semibold text-slate-900">
            The whole product, in one block of text
          </h2>
          <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900 shadow-sm">
            <div className="flex items-center gap-2 border-b border-slate-800 px-4 py-3">
              <Receipt className="h-4 w-4 text-slate-500" aria-hidden />
              <span className="font-mono text-xs text-slate-500">mm test -- pytest</span>
            </div>
            <pre className="overflow-x-auto px-5 py-5 font-mono text-[11px] leading-relaxed text-slate-300 sm:text-xs">
              {RECEIPT}
            </pre>
          </div>
          <p className="mt-4 max-w-2xl text-sm leading-relaxed text-slate-500">
            Every line here is recorded by something that cannot be talked out of it — the
            server logs what it returned, and a wrapper records the real exit code.
          </p>
        </div>
      </section>

      {/* problem */}
      <section className="border-t border-slate-100 bg-slate-50/60 py-16">
        <div className="mx-auto max-w-4xl px-4">
          <p className="mb-2 font-mono text-xs font-medium uppercase tracking-widest text-slate-400">Problem</p>
          <h2 className="mb-8 font-sora text-2xl font-semibold text-slate-900">Three failures nobody can see</h2>
          <div className="grid gap-6 sm:grid-cols-3">
            {[
              { title: "Stale notes beat the code", body: "An agent reads an instruction file written months ago and repeats it confidently while the code says otherwise." },
              { title: "Cost arrives unannounced", body: "Memory tools that capture in the background can spend more tokens than the work itself, discovered on the invoice." },
              { title: "No feedback loop", body: "A memory is recalled, work happens, tests pass or fail — and nothing connects those events, so bad memory persists." },
            ].map((c) => (
              <div key={c.title} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <h3 className="mb-2 font-sora text-base font-semibold text-slate-900">{c.title}</h3>
                <p className="text-sm leading-relaxed text-slate-600">{c.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* how it works */}
      <section className="py-16">
        <div className="mx-auto max-w-4xl px-4">
          <p className="mb-2 font-mono text-xs font-medium uppercase tracking-widest text-slate-400">How it works</p>
          <h2 className="mb-10 font-sora text-2xl font-semibold text-slate-900">Record, verify, correlate</h2>
          <motion.div
            className="space-y-6"
            initial={reduce ? false : "hidden"}
            whileInView={reduce ? undefined : "show"}
            viewport={{ once: true }}
            variants={reduce ? undefined : listStagger}
          >
            {STEPS.map((step) => (
              <motion.div
                key={step.n}
                variants={reduce ? undefined : lineItem}
                className="flex gap-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
              >
                <span className="mt-0.5 shrink-0 font-mono text-2xl font-bold leading-none text-primary/30">{step.n}</span>
                <div>
                  <h3 className="mb-1 font-sora text-base font-semibold text-slate-900">{step.title}</h3>
                  <p className="text-sm leading-relaxed text-slate-600">{step.body}</p>
                </div>
              </motion.div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* decisions */}
      <section className="border-t border-slate-100 bg-slate-50/60 py-16">
        <div className="mx-auto max-w-4xl px-4">
          <p className="mb-2 font-mono text-xs font-medium uppercase tracking-widest text-slate-400">Engineering</p>
          <h2 className="mb-8 font-sora text-2xl font-semibold text-slate-900">Decisions worth defending</h2>
          <div className="grid gap-6 sm:grid-cols-3">
            {DECISIONS.map((d) => (
              <div key={d.title} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <d.icon className="h-6 w-6 text-primary" aria-hidden />
                <h3 className="mb-2 mt-3 font-sora text-base font-semibold text-slate-900">{d.title}</h3>
                <p className="text-sm leading-relaxed text-slate-600">{d.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* bugs found in verification */}
      <section className="py-16">
        <div className="mx-auto max-w-4xl px-4">
          <p className="mb-2 font-mono text-xs font-medium uppercase tracking-widest text-slate-400">What verification caught</p>
          <h2 className="mb-3 font-sora text-2xl font-semibold text-slate-900">Two bugs a unit test could not find</h2>
          <p className="mb-8 max-w-2xl text-sm leading-relaxed text-slate-600">
            Both surfaced only when the server was driven through a real MCP client, which is
            the argument for integration testing in one paragraph.
          </p>
          <div className="grid gap-6 sm:grid-cols-2">
            {BUGS.map((b) => (
              <div key={b.title} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <Bug className="h-5 w-5 text-primary" aria-hidden />
                <h3 className="mb-2 mt-3 font-sora text-base font-semibold text-slate-900">{b.title}</h3>
                <p className="text-sm leading-relaxed text-slate-600">{b.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* honest status */}
      <section className="border-t border-slate-100 bg-slate-50/60 py-16">
        <div className="mx-auto max-w-4xl px-4">
          <p className="mb-2 font-mono text-xs font-medium uppercase tracking-widest text-slate-400">Status</p>
          <h2 className="mb-6 font-sora text-2xl font-semibold text-slate-900">Where it actually stands</h2>
          <ul className="space-y-3 text-sm leading-relaxed text-slate-600">
            <li className="flex gap-3">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-primary/40" />
              <span>74 tests pass on a bare interpreter; the MCP round-trip and full CLI lifecycle are verified against a live client.</span>
            </li>
            <li className="flex gap-3">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-primary/40" />
              <span>A benchmark harness compares five arms across changed decisions, moved code, unanswerable questions and poisoned memories — <strong className="font-medium text-slate-900">no results published yet</strong>, because nobody has run the paid arm.</span>
            </li>
            <li className="flex gap-3">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-primary/40" />
              <span>Single-user and local. Team sharing works through committed memory files and a CI gate; a hosted service does not exist and won't until a team asks.</span>
            </li>
          </ul>
        </div>
      </section>

      {/* stack + CTA */}
      <section className="border-t border-slate-100 py-16">
        <div className="mx-auto max-w-4xl px-4">
          <p className="mb-2 font-mono text-xs font-medium uppercase tracking-widest text-slate-400">Stack</p>
          <h2 className="mb-6 font-sora text-2xl font-semibold text-slate-900">Built with</h2>
          <div className="flex flex-wrap gap-2">
            {["Python", "MCP SDK", "SQLite + FTS5", "pytest", "GitHub Actions", "Zero runtime deps"].map((t) => (
              <Badge key={t} variant="secondary" className="text-sm font-normal">{t}</Badge>
            ))}
          </div>
          <div className="mt-10 flex flex-wrap gap-3">
            <Button asChild size="lg" className="rounded-xl shadow-sm shadow-primary/10">
              <a href={REPO} target="_blank" rel="noopener noreferrer">
                <Github className="mr-2 h-4 w-4" />
                View on GitHub
              </a>
            </Button>
            <Button asChild size="lg" variant="outline" className="rounded-xl border-slate-200">
              <Link href="/#projects">
                <ArrowLeft className="mr-2 h-4 w-4" />
                Back to projects
              </Link>
            </Button>
          </div>
        </div>
      </section>
    </PageLayout>
  );
}
