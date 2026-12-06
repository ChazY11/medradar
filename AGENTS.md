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

## Measuring

Six instruments in this repository lie quietly, all measured the hard way in one session. Each one produced a number
that looked wrong about the code and was wrong about the measurement.

**1. PowerShell `>` does not pass bytes through.** `python tool.py --stdout > out.txt` writes UTF-16, so a 14,156-byte
file becomes 27,466 bytes and a diff of the two looks like a 94% generator bug. It was the redirect. Use
`subprocess.run(...).stdout`, or `Set-Content -Encoding UTF8` and check the byte count before believing a comparison.
This corrupted three separate measurements in one session; two were caught only because the number was implausible.

**2. `pytest -q` prints no summary line here.** Measured on a six-test file:

```
-q                                      no "passed" line at all
-q --no-header                          no "passed" line at all
-q --no-header -p no:cacheprovider      no "passed" line at all
(no -q)                                 6 passed in 0.07s
```

So `python -m pytest -q | tail -1` shows dots and no count. To quote a number, drop `-q`, or count with
`python -m pytest tests --collect-only -q`.

**3. `Path.read_text()` normalises newlines; `read_bytes()` does not.** A file that is CRLF on disk and LF in git reads
as LF through `read_text`, so a text comparison passes where a byte comparison fails. `tools/README.md` is exactly
this case: 14,298 bytes with 142 CRLF on the working copy, 14,156 bytes with none in the blob, and `--check` passes on
both because it compares text. **Do not "optimise" such a check to bytes** - the checkout is LF and a Windows
regeneration can be CRLF.

**4. A triple quote written inside your own prose ends the docstring.** Recording a measurement that contains a
`body = f` followed by three quote characters, or a test whose header quotes the anchor it checks, closes the
string early and the file stops parsing - at a line the error message points to, which is *after* the real
mistake. This happened four times in one session: a round-13 test header, the anchor tool twice, and the
front-door test. Describe the literal instead of quoting it (write 「三引号」 rather than the characters), or use
four quotes, and if a syntax error names a Chinese character that looks perfectly fine, suspect the docstring
closed above it.

**5. `Set-Content -Encoding UTF8` writes a BOM, and a BOM kills a shell script.** Windows PowerShell's `UTF8` is
UTF-8 **with** a byte-order mark (`EF BB BF`), not without. A file whose first bytes are `EF BB BF` followed by
`#!/bin/sh` has no shebang on line one, so the kernel cannot find an interpreter and systemd reports the least
informative status in its vocabulary:

```
/srv/medradar/intel/daily_brief.sh: line 1: ﻿#!/bin/sh: No such file or directory
systemctl show medradar-daily.service -p Result -p ExecMainStatus --value
  exit-code
  203                      # SD_EXIT_EXEC - the binary could not be executed
```

Measured 2026-12-06: three files written the same way carried the BOM - `deploy/intel/daily_brief.sh`,
`deploy/systemd/medradar-daily.service`, `deploy/systemd/medradar-daily.timer`. The timer was enabled, appeared in
`systemctl list-timers` with a next run, and **would have failed at 07:00 every morning** with one journal line and
no brief. It was live in production for four hours before a manual `systemctl start` surfaced it.

The deploy copies `deploy/intel/*.sh` verbatim over the installed copy, so a clean hand-installed file is luck, not
a guarantee. Use `-Encoding utf8NoBOM` (PowerShell 7) or write the bytes from Python, and
`tests/test_no_shell_script_starts_with_a_bom.py` now fails if any `.sh`, `.service`, `.timer` or `.rules` under
`deploy/` or `tools/` starts with a BOM or carries CRLF.

**6. A unit that is installed, enabled and scheduled may still be unable to start.** `systemctl is-enabled` says
`enabled`, `is-active` says `active`, `list-timers` shows a next run - and `ExecStart` fails every time. Nothing
short of running it once proves otherwise:

```
systemctl start medradar-daily.service
systemctl show medradar-daily.service -p Result -p ExecMainStatus --value
```

The founder's question — 「修了之后必须问：谁跑它、从哪儿跑」 — is answered by that pair of commands, not by the
existence of the unit file.

**The common shape**: all six are a number about the wrong subject. Before quoting a measurement, ask what the
instrument produced rather than what the code produced - the answer is in `LEARNINGS.md`'s 「一个数在对错的题目上」,
which lists eleven more.

## Hard rules

- **CI must stay green** (7 jobs). A red pipeline is a P0, not a background annoyance.
- **Never fabricate a number.** If a table cannot be read, print `—` and say which table failed.
- **Rows are not records.** Any count of a link table states which of the two it is (see `CONSTITUTION.md`).
- **Deploy is part of the round.** A change that exists only in the worktree is not delivered.
- **Restore first, diagnose second** when the service is wedged; write the root cause in `KNOWN_ISSUES.md` the same round.
- **Do not widen the product.** No new business line, no new visual direction, no scope creep dressed as initiative.
- **Placeholders, never invented values**, when a fact is missing: write `[TARGET]`, `[DATE]`, `[COUNT]` rather than a plausible guess.
