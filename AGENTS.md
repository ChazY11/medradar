# AGENTS.md — how a session works on this repository

Read this first. It is the entry point for any agent (or human) starting work here, and it is written so that a session with **no chat
history** can resume correctly from the repository alone.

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
| The order to merge this branch in | `docs/radar/MERGE_PLAN.md` (re-read its counts; they age) |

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

## Editing a large file

`medradar/radar/pages.py` is **12,090 lines** with **265 functions**, and it repeats itself: 12 branches open
`body = f` + three quotes, 26 open `return {`, 193 open `<p class="small muted">`. **Any anchor shorter than a few
lines is likely to be ambiguous, and it fails in two ways that both look like success:**

- **two matches** — the edit lands on the first one, which may be a different function
- **one match** — *uniqueness is not location*: a unique anchor can still sit 4,500 lines above the function it was
  meant for

Both happened here. In one round `"sample": sample}` matched `_patents`' return instead of `summary`'s; in another a
body assignment that was unique in the file belonged to a `landing` page rather than the map, and only a `NameError`
at render time caught it.

**Before editing any file over ~500 lines, check the anchor:**

```
python tools/anchor_check.py medradar/radar/pages.py --anchor-file anchor.txt
python tools/anchor_check.py medradar/radar/groups.py 'def summary(store, group: Group) -> dict[str, Any]:'
python tools/anchor_check.py medradar/radar/pages.py --context 2 'return {'
```

It prints every match with its line number **and its enclosing function** — the second column is the point, because a
unique match in the wrong function passes a uniqueness check. Exit `0` unique, `1` ambiguous, `2` absent.

**Then edit one insertion at a time and re-import after each.** A `NameError` at render time costs a rebuild; an
`anchor_check` costs 0.2 seconds.

## Hard rules

- **CI must stay green** (7 jobs). A red pipeline is a P0, not a background annoyance.
- **Never fabricate a number.** If a table cannot be read, print `—` and say which table failed.
- **Rows are not records.** Any count of a link table states which of the two it is (see `CONSTITUTION.md`).
- **Deploy is part of the round.** A change that exists only in the worktree is not delivered.
- **Restore first, diagnose second** when the service is wedged; write the root cause in `KNOWN_ISSUES.md` the same round.
- **Do not widen the product.** No new business line, no new visual direction, no scope creep dressed as initiative.
- **Placeholders, never invented values**, when a fact is missing: write `[TARGET]`, `[DATE]`, `[COUNT]` rather than a plausible guess.
