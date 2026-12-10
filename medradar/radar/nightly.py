"""The nightly run's own account of what it did, step by step.

Every step of `deploy/preprint_nightly.sh` swallows its failure with `|| true`, which is correct: a
blocked source is a normal night, not an outage. The cost is that a step doing nothing left no trace -
measured in November, the patent lane returned 503 every night for a week and the first thing to notice
was a health check, not the pipeline that was failing.

Each step now appends one JSON line here, and `/sources` prints the latest run. Reading is bounded and
tolerant: a torn line is skipped, an absent file is a stated gap, and nothing here can fail a page.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

DEFAULT_DIR = "/srv/medradar/data/radar"
KEEP_LINES = 400


def ledger_path(directory: str | os.PathLike[str] | None = None) -> Path:
    base = Path(directory or os.environ.get("MEDRADAR_RADAR_DIR") or DEFAULT_DIR)
    return base / "nightly.jsonl"


def _step_deltas(rows: list[dict[str, Any]], run_id: str) -> list[dict[str, Any]]:
    """Per step: this run's counts, the previous run's, and the change.

    Only steps that recorded counts appear - a tick with no numbers is not evidence of anything, and inventing a zero would
    turn "not measured" into "produced nothing".
    """
    this_run: dict[str, dict[str, int]] = {}
    previous: dict[str, dict[str, int]] = {}
    seen_runs: list[str] = []
    for row in rows:
        run = row.get("run")
        if run not in seen_runs:
            seen_runs.append(run)
    older = [run for run in seen_runs if run != run_id]
    # Round 660. **The baseline must be a run that measured the same steps.**
    #
    # Measured 2026-12-10 on `/ops`: 40 of 41 steps read 「无上次可比」. The ledger held 21 runs; the two most
    # recent were
    #
    #     2026-12-09T20:32:01+00:00    3 steps
    #     2026-12-09T22:01:48+00:00   41 steps   ← the run being displayed
    #
    # `older[-1]` picked the 3-step one, so the intersection was 2 steps out of 41 and the 「相对上次的变化」
    # column — the whole reason that table exists — had nothing to compare against. A partial run is a run that
    # was interrupted or started dry; it is real evidence about that night and poor evidence about the pipeline.
    #
    # Rule: prefer the most recent run whose step count is at least half of this one's. If no run qualifies (a
    # first night, or a ledger of interrupted runs only), fall back to the previous entry so the column still says
    # 「无上次可比」 for an honest reason rather than for a structural one.
    _step_counts: dict[str, int] = {}
    for row in rows:
        _step_counts[str(row.get("run"))] = _step_counts.get(str(row.get("run")), 0) + 1
    _this_steps = _step_counts.get(str(run_id), 0)
    if _this_steps:
        _comparable = [run for run in older if _step_counts.get(run, 0) * 2 >= _this_steps]
    else:
        _comparable = older
    last_other = (_comparable or older or [None])[-1]
    # Round 75: a rehearsal is not evidence about acquisition (round 62's rule), and it is not evidence about a stall
    # either. Measured tonight: three dry runs in a row with identical counts (stored 0, restricted 6) made `stall audit`
    # report a stalled pipeline on a night that never really ran.
    for row in rows:
        if row.get("dry"):
            continue
        counts = row.get("counts")
        if not isinstance(counts, dict):
            continue
        clean = {}
        for key, value in counts.items():
            # Round 660b. **int() rejects a decimal, and the key then disappears from the baseline.**
            #
            # disk preflight reports ree_gb 7.68. int(7.68) raises nothing — it truncates to 7 — but a
            # *string* such as "7.68" raises ValueError, and this loop then continues, so that key is
            # never in previous and every night reads 无上次可比 for it. A count that can be fractional is a
            # count; only the rendering decides how many digits to show.
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            clean[str(key)] = int(number) if number.is_integer() else number
        if not clean:
            continue
        if row.get("run") == run_id:
            this_run[str(row.get("step"))] = clean
        elif last_other is not None and row.get("run") == last_other:
            previous[str(row.get("step"))] = clean
    # Per step, the counts from every run in order, so a flat line can be counted rather than eyeballed.
    history: dict[str, list[dict[str, int]]] = {}
    for row in rows:
        counts = row.get("counts")
        if not isinstance(counts, dict):
            continue
        clean = {}
        for key, value in counts.items():
            # Round 660b. **int() rejects a decimal, and the key then disappears from the baseline.**
            #
            # disk preflight reports ree_gb 7.68. int(7.68) raises nothing — it truncates to 7 — but a
            # *string* such as "7.68" raises ValueError, and this loop then continues, so that key is
            # never in previous and every night reads 无上次可比 for it. A count that can be fractional is a
            # count; only the rendering decides how many digits to show.
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            clean[str(key)] = int(number) if number.is_integer() else number
        if clean:
            history.setdefault(str(row.get("step")), []).append(clean)

    def _streak(step: str, current: dict[str, int]) -> int:
        """How many consecutive runs ended with exactly these counts.

        Round 48. 「持平」 said a number did not move; three nights of it says the lane has stopped, and the reader should
        not have to scroll six nights to notice. The rule is stated where the number is shown: the last N runs carried
        identical counts for this step.
        """
        series = history.get(step) or []
        run = 0
        for item in reversed(series):
            if item == current:
                run += 1
            else:
                break
        return run

    out = []
    for step, counts in sorted(this_run.items()):
        before = previous.get(step) or {}
        change = {}
        for key, value in counts.items():
            if key in before:
                change[key] = value - before[key]
        out.append({"step": step, "counts": counts, "previous": before, "change": change,
                    "compared_with": last_other, "streak": _streak(step, counts)})
    return out


def read(directory: str | os.PathLike[str] | None = None, *, limit_steps: int = 20) -> dict[str, Any]:
    """The most recent run and its steps. `available: False` means nothing has run yet."""
    path = ledger_path(directory)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        # Every return must carry every key: the first version of round 46's `deltas` was only added to the success path,
        # so a caller reading a ledger that had never run got KeyError instead of "nothing ran yet" (measured on the server).
        return {"available": False, "run": None, "steps": [], "failed": [], "deltas": [],
                "total_steps": 0, "truncated": False}
    rows = []
    for line in lines:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue          # a half-written line from a killed night is not a reason to 500
    if not rows:
        # Every return must carry every key: the first version of round 46's `deltas` was only added to the success path,
        # so a caller reading a ledger that had never run got KeyError instead of "nothing ran yet" (measured on the server).
        return {"available": False, "run": None, "steps": [], "failed": [], "deltas": [],
                "total_steps": 0, "truncated": False}
    run_id = rows[-1].get("run")
    start_row: dict[str, Any] = {}
    for row in reversed(rows):
        if row.get("step") == "_start":
            run_id = row.get("run")
            start_row = row
            break
    steps = [row for row in rows if row.get("run") == run_id and row.get("step") != "_start"]
    # Round 46: what each step produced, and how that compares with the run before. A step that reports 「ok」 for six
    # nights while storing nothing is indistinguishable from a healthy one on a tick-only ledger.
    deltas = _step_deltas(rows, run_id)
    # A run that never reached `done` was interrupted - killed by hand, by a timeout, or by the box
    # going away. Measured 2026-11-28: an aborted test left a two-step run in the ledger, and the page
    # presented it as 最近一次夜间任务, which reads as "the job ran and this is what it did".
    interrupted = bool(steps) and not any(row.get("step") == "done" for row in steps)
    shown = steps[-limit_steps:]
    return {
        "available": True,
        "run": run_id,
        "deltas": deltas,
        # Measured 2026-11-30: a run with 29 steps was presented as "共 20 步" because the slice was the only thing the
        # page saw. Showing a window and calling it the whole is the same lie as a truncated export labelled as the set.
        "steps": shown,
        "total_steps": len(steps),
        "truncated": len(shown) < len(steps),
        "failed": [row.get("step") for row in steps if not row.get("ok")],
        "interrupted": interrupted,
        "dry": bool(start_row.get("dry")),
    }


def attempted_nights(directory: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Every night the timer started, whether or not it reached the patent step.

    Round 160 (audit 32). `patent_nights()` counts runs that wrote a `patents:*` row - which is right for "what did the patent lane
    produce" and wrong for "how long has this lane been failing", because a run that dies earlier leaves no `patents:*` row. Measured:
    32 runs started, 22 reached the patent step, and the 2026-12-01 run left **no rows at all**. A stop rule that only counts the 22 can
    stay below its threshold forever while the lane is completely dead.
    """
    path = ledger_path(directory)
    try:
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return {"available": False, "nights": [], "reason": "没有夜间账本"}

    runs: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for row in rows:
        run = str(row.get("run") or "")
        step = str(row.get("step") or "")
        if not run:
            continue
        if run not in runs:
            runs[run] = {"run": run, "net": 0, "reached_patent": False, "aborted": False,
                         "dry": False, "patent_rows": 0}
            order.append(run)
        entry = runs[run]
        entry["dry"] = entry["dry"] or bool(row.get("dry"))
        if step.startswith("patents"):
            entry["reached_patent"] = True
            entry["patent_rows"] += 1
            counts = row.get("counts") or {}
            entry["net"] += int(counts.get("net") or 0)
        elif step == "aborted":
            entry["aborted"] = True
    nights = [runs[run] for run in order]
    for night in nights:
        budget = night.get("budget")
        if budget and not int(night.get("requests") or 0):
            night["requests"] = int(budget.get("requests") or 0)
            night["blocked"] = int(budget.get("blocked") or 0)
            night["from_budget_only"] = True
    return {"available": bool(nights), "nights": nights,
            "started": len(nights),
            "reached": sum(1 for night in nights if night["reached_patent"]),
            "aborted": sum(1 for night in nights if night["aborted"]),
            "reason": ""}


def patent_weeks(directory: str | os.PathLike[str] | None = None, *, limit: int = 8) -> dict[str, Any]:
    """The patent lane grouped by ISO week: how many nights ran, how many gained, what they spent.

    Round 148. The per-night table answers 「what happened that night」; nobody can read nine rows and answer 「is this route working this
    week」. Grouping uses the **same** `patent_nights()` model, so a field rename moves this too (round 144's lesson).
    """
    model = patent_nights(directory, limit=10_000)
    if not model.get("available"):
        return {"available": False, "weeks": [], "reason": model.get("reason") or "没有夜间账本"}

    from datetime import date

    buckets: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for night in model["nights"]:
        stamp = str(night.get("run") or "")[:10]
        try:
            year, week, _ = date.fromisoformat(stamp).isocalendar()
        except ValueError:
            continue
        label = f"{year}-W{week:02d}"
        if label not in buckets:
            buckets[label] = {"week": label, "nights": 0, "real": 0, "gaining": 0,
                              "requests": 0, "blocked": 0, "with_budget": 0}
            order.append(label)
        entry = buckets[label]
        entry["nights"] += 1
        if night.get("dry"):
            continue
        entry["real"] += 1
        if int(night.get("net") or 0) > 0:
            entry["gaining"] += 1
        if night.get("has_budget"):
            entry["with_budget"] += 1
            entry["requests"] += int(night.get("requests") or 0)
            entry["blocked"] += int(night.get("blocked") or 0)
    rows = [buckets[label] for label in order[-limit:]]
    for row in rows:
        row["avg_requests"] = round(row["requests"] / row["with_budget"], 1) if row["with_budget"] else None
        row["blocked_share"] = round(row["blocked"] * 100 / row["requests"]) if row["requests"] else None
    return {"available": bool(rows), "weeks": rows, "reason": ""}


def patent_nights(directory: str | os.PathLike[str] | None = None, *, limit: int = 10) -> dict[str, Any]:
    """What the ledger itself says the patent lane produced, night by night.

    Round 84, clause (1). The page used to carry 「按实测产能：一晚净增 89 条」 — and that 89 came from a manual run I
    typed, not from a recorded night. Measured: the ledger holds 22 runs with a patent step, and **every one of them
    recorded net 0**. A rate the ledger has never seen is not a rate; it is a hope with a number on it.
    """
    path = ledger_path(directory)
    try:
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return {"available": False, "nights": [], "dry_nights": 0, "real_nights": 0,
                "with_gain": 0, "total_net": 0, "average": None, "reason": "没有夜间账本"}
    runs: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for row in rows:
        step = str(row.get("step") or "")
        if not step.startswith("patents"):
            continue
        run = str(row.get("run") or "")
        if run not in runs:
            runs[run] = {"run": run, "net": 0, "written": 0, "errors": 0, "dry": bool(row.get("dry")),
                         "has_budget": False}
            order.append(run)
        counts = row.get("counts") or {}
        entry = runs[run]
        # Round 167: `patents_budget` is a **summary of the three attempts on the same night**, not a fourth attempt. Adding its
        # `requests` to the per-step totals counted the night twice - measured: 48 real requests shown as 96, printed as 「用掉上限的
        # 369%」 against a 26-request cap. Its numbers go to a separate field.
        if step == "patents_budget":
            # Never added to the totals. A night that recorded only the budget row (older runs, and the shared-parser fixtures) still has
            # to report its spend, so the summary stands in for missing detail below - it is a fallback, not a fourth attempt.
            entry["budget"] = {"requests": int(counts.get("requests") or 0),
                               "blocked": int(counts.get("blocked") or 0)}
            entry["has_budget"] = True
            continue
        # Round 144: "no budget recorded" and "a budget of zero" both ended up as requests == 0, so a night that recorded nothing was
        # indistinguishable from one that recorded a deliberate zero. The page needs the difference (it prints 「—」 for the first and
        # 「0」 for the second), and so does the check - so the flag is set in the one place both read.
        if isinstance(counts, dict) and "requests" in counts:
            entry["has_budget"] = True
        entry["net"] += int(counts.get("net") or 0)
        # Round 97: requests are the unit of the night, so net-per-request is the rate that can be trusted.
        entry["requests"] = int(entry.get("requests") or 0) + int(counts.get("requests") or 0)
        entry["blocked"] = int(entry.get("blocked") or 0) + int(counts.get("blocked") or 0)
        entry["written"] += int(counts.get("written") or counts.get("rows") or 0)
        entry["errors"] += int(counts.get("errors") or 0)
        entry["dry"] = entry["dry"] or bool(row.get("dry"))
    nights = [runs[run] for run in order[-limit:]]
    # Round 167: a night that recorded only the budget row still has to report its spend. The summary stands in for missing detail; it is
    # never added on top of it.
    for night in nights:
        budget = night.get("budget")
        if budget and not int(night.get("requests") or 0):
            night["requests"] = int(budget.get("requests") or 0)
            night["blocked"] = int(budget.get("blocked") or 0)
            night["from_budget_only"] = True
    real = [n for n in nights if not n["dry"]]
    gaining = [n for n in real if n["net"] > 0]
    total = sum(n["net"] for n in real)
    return {
        "available": bool(nights),
        "nights": nights,
        "dry_nights": sum(1 for n in nights if n["dry"]),
        "real_nights": len(real),
        "with_gain": len(gaining),
        "total_net": total,
        # Only nights that actually gained may set a rate: averaging in the blocked ones would describe a lane nobody has.
        "average": (total / len(real)) if real else None,
        "average_of_gaining": (total / len(gaining)) if gaining else None,
        "requests": sum(n.get("requests", 0) for n in real),
        "blocked": sum(n.get("blocked", 0) for n in real),
        "net_per_request": (total / sum(n.get("requests", 0) for n in real))
                           if sum(n.get("requests", 0) for n in real) else None,
    }


def summary_for_page(directory: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """What /sources prints: the run, its steps, and how many of them reported a failure."""
    data = read(directory)
    if not data.get("available"):
        return {"available": False, "note": "还没有记录过夜间任务", "deltas": []}
    steps = data.get("steps") or []
    return {
        "available": True,
        # Round 48: `read()` computes the per-step counts and streaks; this dict is what the pages actually receive, so
        # leaving it out here made the stall marker unreachable outside a unit test (found by reading the live page's keys).
        "deltas": list(data.get("deltas") or []),
        # Keep the ISO form: the page formats it, and a half-converted string is what made the age unreadable.
        "run": str(data.get("run") or ""),
        "total_steps": data.get("total_steps"),
        "truncated": data.get("truncated"),
        "failed": list(data.get("failed") or []),
        "interrupted": bool(data.get("interrupted")),
        "dry": bool(data.get("dry")),
        "steps": [{"step": row.get("step"), "ok": bool(row.get("ok")),
                   "at": str(row.get("at") or "")[:19].replace("T", " "),
                   "note": row.get("note") or ""} for row in steps],
        "failed": data.get("failed") or [],
        "count": len(steps),
        "interrupted": bool(data.get("interrupted")),
        "dry": bool(data.get("dry")),
    }


__all__ = ["DEFAULT_DIR", "KEEP_LINES", "ledger_path", "read", "summary_for_page"]
