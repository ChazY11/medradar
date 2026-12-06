# AGENTS.md — how a session works on this repository

Read this first. It is the entry point for any agent (or human) starting work here, and it is written so that a session with **no chat
history** can resume correctly from the repository alone.

## Read this first

**`docs/DATA_STRATEGY.md` decides what a round is for.** MedRadar is an industry-perception radar, not a database and not a test platform: the objective
function is *how fast we find a material change that was publicly disclosed*, not rows, tests, PRs or milliseconds. Founder directives 001 and 003 are
persisted there. If this session has no chat history, that file — not the last commit message — says what to do next.

A round that does not improve a source, event perception, evidence quality or coverage is off-strategy; two in a row means stop and re-read the
strategy file (directive §12).

## Where truth lives

| Question | File |
| --- | --- |
| What is shipped and measured right now | `PROJECT_STATE.yaml` (single hand-edited source; regenerate views with `tools/governance/gen_views.py`) |
| What the product is and is not | `PRODUCT_VISION.md` |
| Rules that outrank convenience | `CONSTITUTION.md` |
| What to do next, in priority order | `BACKLOG.md` |
| Why something is the way it is | `DECISIONS.md` |
| What already went wrong | `LEARNINGS.md` |
| What is broken today | `KNOWN_ISSUES.md` |
| What must pass before a commit | `QUALITY_GATES.md` |
| Nightly / deploy / probe operation | `docs/radar/OPS.md` (generated) |

**Do not treat a plan, a prototype or an unverified claim as shipped.** If `PROJECT_STATE.yaml` and a page disagree, the page and the database
win, and the state file is the bug.

## The loop (one round = one verifiable outcome)

1. **UNDERSTAND** — `git log --oneline -5`, `git status`, run the full suite, read `KNOWN_ISSUES.md` and the last `docs/radar/AUDIT_*.md`.
   Check that what the docs claim matches what the box does.
2. **PRIORITISE** — pick from `BACKLOG.md` by P0 → P1 → P2. A P0 (data truth, outage, security boundary) pre-empts a feature.
3. **PLAN** — state the change boundary, the rollback, and the number you will measure before/after. If you cannot name the number, the task
   is not ready.
4. **IMPLEMENT** — reuse what is proven. Never hide an unresolved problem behind a new abstraction. Never replace working code with a promise.
5. **VERIFY** — `python -m pytest -q`, `python tools/governance/check_licence.py`, then **on the server**: deploy, `tools/selfcheck.py
   --record`, and a real HTTP/browser check of the pages you touched. Numbers, not adjectives.
6. **CHALLENGE** — did this fix the cause or the symptom? Did it break a neighbouring page? Is there a simpler change? If there is no
   independent sub-agent, write **"本轮为自审"** rather than claiming an independent audit.
7. **COMMIT** — branch → PR → CI green → merge. `feat/intel-v2` is the working branch; `main` is the reference ref.
8. **LEARN** — a failure worth remembering goes into `LEARNINGS.md` with prevention, and into a test when it can be automated.
9. **CONTINUE** — next item from the backlog, or stop and write a checkpoint.

## Hard rules

- **CI must stay green** (7 jobs). A red pipeline is a P0, not a background annoyance.
- **Never fabricate a number.** If a table cannot be read, print `—` and say which table failed.
- **Rows are not records.** Any count of a link table states which of the two it is (see `CONSTITUTION.md`).
- **Deploy is part of the round.** A change that exists only in the worktree is not delivered.
- **Restore first, diagnose second** when the service is wedged; write the root cause in `KNOWN_ISSUES.md` the same round.
- **Do not widen the product.** No new business line, no new visual direction, no scope creep dressed as initiative.
- **Placeholders, never invented values**, when a fact is missing: write `[TARGET]`, `[DATE]`, `[COUNT]` rather than a plausible guess.
