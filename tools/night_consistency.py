"""Do the ages the pages print agree with each other, and with the last night that actually finished?

Why this exists
---------------
`/ops` prints how long ago each materialised table was rebuilt, and `/sources` prints when the counts were refreshed. Those are
two views of one night. If a table says "3 天前" while the ledger's last completed run was last night, one of two things is
true, and both matter:

- a nightly step silently stopped writing (the table is stale while the run reports `done`), or
- the table is written by something else and the page is comparing incomparable things.

Either way the reader is being given an age that does not describe the deployment. This walks the ledger and the files on disk
and says which of those it is.

    python tools/night_consistency.py            # exit 0 agree, 1 a step did not write, 3 cannot say

It reads only what exists: no database, no network. `MEDRADAR_RADAR_DIR` picks the directory.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

#: A table older than the last completed run by more than this is a step that stopped writing, not clock skew.
SLACK_HOURS = 26.0

#: Files whose mtime is the "written at" evidence. The JSON ones are produced by the nightly; the sqlite-backed tables are
#: read inside the database, so they are listed separately below.
ARTIFACTS: tuple[tuple[str, str], ...] = (
    ("maude_code_scope.json", "产品码口径"),
    ("specialty_stats.json", "领域分布"),
    ("failure_sweep.json", "失效窗口扫描"),
    ("paper_abstracts.json", "论文摘要缓存"),
    ("selfcheck_history.jsonl", "自检历史"),
)

#: Tables inside the reference database, read through the same connection the pages use.
TABLES: tuple[tuple[str, str, str], ...] = (
    ("maude_code_scope", "computed_at", "产品码口径（表）"),
    ("failure_sweep", "swept_at", "失效窗口扫描（表）"),
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse(stamp: Any) -> datetime | None:
    text = str(stamp or "").strip()
    if not text:
        return None
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


#: Steps the nightly may record as `skip` **with a reason**, and what that excuses: a bounded resource that is genuinely
#: exhausted is not a step that stopped writing, and calling it one would make this checker cry wolf.
SKIP_EXCUSES: dict[str, tuple[str, ...]] = {
    "failure sweep": ("没有待扫的", "nothing left"),
}


def _live_excuse(step: str, db: str) -> str:
    """Ask the source of truth whether a bounded resource is actually exhausted, instead of trusting an old ledger row.

    Round 98: the run that produced the 81-hour-old `failure_sweep` recorded `ok swept: 0` (the format before the fix), so
    there was no `skip` row to explain it. Back-filling the ledger would be fabricating history; measuring now is evidence.
    """
    if step != "failure sweep":
        return ""
    # A measurement on a database that is not there proves nothing: opening sqlite would create an empty one, the census
    # would be 0, and "pending 0 of 0" would read as "everything is swept". Measured that way in the first test run.
    if not Path(db).is_file():
        return ""
    try:
        import sys
        from pathlib import Path as _P

        root = _P(__file__).resolve().parents[1]
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from medradar.radar.code_census import pending_codes
        from medradar.radar.reference import UdiReference

        store = UdiReference(_P(db))
        try:
            census, pending = pending_codes(store, max_codes=1)
        finally:
            store.close()
    except Exception:  # noqa: BLE001 - a checker that cannot measure says nothing
        return ""
    if pending or not census:
        return ""
    return f"此刻实测：注册产品码 {len(census)} 个，待扫 0 个——这张表旧是因为没有东西可写"


#: Which ledger step writes which artifact. The labels are Chinese and the step names are English, so string matching
#: between them finds nothing - measured in the first version of this checker.
STEP_BY_LABEL: dict[str, str] = {
    "失效窗口扫描": "failure sweep",
    "失效窗口扫描（表）": "failure sweep",
    "产品码口径": "code scope",
    "产品码口径（表）": "code scope",
    "领域分布": "code leaders",
    "论文摘要缓存": "abstracts",
    "自检历史": "selfcheck",
}


def _excuse_for(label: str, skipped: list[dict[str, Any]], db: str = "") -> str:
    """Does a `skip` in this run explain why this artifact is old? Only the steps listed in SKIP_EXCUSES may, and only
    when the note admits the resource is exhausted rather than failing."""
    for step, phrases in SKIP_EXCUSES.items():
        if STEP_BY_LABEL.get(label) != step:
            continue
        for item in skipped:
            if item["step"] != step:
                continue
            note = item["note"]
            if any(phrase in note for phrase in phrases):
                return note
    # No skip row in that run: measure instead. A stale artifact explained by a measurement is still explained.
    return _live_excuse(step, db)


def skipped_steps(radar_dir: Path, run: str) -> list[dict[str, Any]]:
    """Steps in this run that were skipped, with their notes - the evidence that an old artifact is old on purpose."""
    path = radar_dir / "nightly.jsonl"
    out: list[dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if str(row.get("run") or "") != run:
            continue
        status = str(row.get("status") or "")
        step = str(row.get("step") or "")
        note = str(row.get("note") or "")
        if status == "skip" and step:
            out.append({"step": step, "note": note})
    return out


def last_completed_run(radar_dir: Path) -> dict[str, Any] | None:
    path = radar_dir / "nightly.jsonl"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    runs: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        run = str(row.get("run") or "")
        if not run:
            continue
        if run not in runs:
            runs[run] = {"run": run, "done": None, "dry": False, "aborted": False}
            order.append(run)
        entry = runs[run]
        entry["dry"] = entry["dry"] or bool(row.get("dry"))
        step = str(row.get("step") or "")
        if step == "done" and row.get("ok"):
            entry["done"] = str(row.get("at") or "")
        if row.get("step") and not row.get("ok") and str(row.get("status") or "") == "fail":
            entry["aborted"] = entry["aborted"] or (step == "aborted")
    for run in reversed(order):
        entry = runs[run]
        if entry["done"] and not entry["dry"]:
            return entry
    return None


def audit(radar_dir: str | os.PathLike[str] | None = None, *, db: str | None = None) -> dict[str, Any]:
    root = Path(radar_dir or os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    run = last_completed_run(root)
    if run is None:
        return {"verdict": "unknown", "reason": "账本里没有一次真实跑完的夜晚——没有可比的时间",
                "findings": [], "checked": 0}

    done_at = _parse(run["done"])
    if done_at is None:
        return {"verdict": "unknown", "reason": f"账本里 done 的时间读不出来：{run['done']!r}",
                "findings": [], "checked": 0}

    findings: list[dict[str, Any]] = []
    explained: list[dict[str, Any]] = []
    skipped = skipped_steps(root, run["run"])
    checked = 0
    ages: list[tuple[str, float]] = []
    now = _now()

    # Defined before the artifact loop: the loop can ask for a live excuse, which needs the database path.
    database = db or os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"

    for name, label in ARTIFACTS:
        path = root / name
        if not path.is_file():
            continue
        checked += 1
        written = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
        hours_behind = (done_at - written).total_seconds() / 3600.0
        ages.append((label, (now - written).total_seconds() / 3600.0))
        if hours_behind > SLACK_HOURS:
            excuse = _excuse_for(label, skipped, database)
            if excuse:
                explained.append({"label": label, "note": excuse})
            else:
                findings.append({
                    "label": label,
                    "file": name,
                    "written": written.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "run": run["run"],
                    "detail": f"{label} 的文件比最近一次跑完的夜晚旧 {hours_behind:.0f} 小时——这一步没有写，"
                              "但账本说整晚 done 了",
                })

    if Path(database).is_file():
        import sqlite3

        try:
            conn = sqlite3.connect(f"file:{database}?mode=ro", uri=True, timeout=60)
        except sqlite3.Error:
            conn = None
        if conn is not None:
            try:
                for table, column, label in TABLES:
                    try:
                        row = conn.execute(f"SELECT MAX({column}) FROM {table}").fetchone()
                    except sqlite3.Error:
                        continue
                    stamp = row[0] if row else None
                    written = _parse(stamp)
                    if written is None:
                        continue
                    checked += 1
                    ages.append((label, (now - written).total_seconds() / 3600.0))
                    hours_behind = (done_at - written).total_seconds() / 3600.0
                    if hours_behind > SLACK_HOURS:
                        excuse = _excuse_for(label, skipped, database)
                        if excuse:
                            explained.append({"label": label, "note": excuse})
                        else:
                            findings.append({
                                "label": label,
                                "file": f"{table}.{column}",
                                "written": str(stamp),
                                "run": run["run"],
                                "detail": f"{label} 的时间比最近一次跑完的夜晚旧 {hours_behind:.0f} 小时",
                            })
            finally:
                conn.close()

    # The second question: if two of these came from the same run, their ages should be close. A spread wider than a night
    # means the numbers a reader sees side by side were produced at different times.
    explained_labels = {item["label"] for item in explained}
    live_ages = [age for label, age in ages if label not in explained_labels]
    spread = (max(live_ages) - min(live_ages)) if len(live_ages) > 1 else 0.0
    if spread > 24.0:
        findings.append({
            "label": "跨表不一致",
            "file": "",
            "written": "",
            "run": run["run"],
            "detail": f"同一页上的几张表相差 {spread:.0f} 小时——它们不是同一次夜间写的，读者却在同一行比较",
        })

    return {"verdict": "findings" if findings else "ok", "reason": "", "findings": findings,
            "explained": explained,
            "checked": checked, "run": run["run"], "done_at": run["done"], "spread_hours": round(spread, 1),
            "ages": [{"label": label, "hours": round(hours, 1)} for label, hours in ages]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar-dir", default=None)
    parser.add_argument("--db", default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = audit(args.radar_dir, db=args.db)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        if report["verdict"] == "unknown":
            print(f"  说不了：{report['reason']}")
        else:
            print(f"  最近一次跑完的夜晚：{report['done_at']}（{report['run']}）· 核对了 {report['checked']} 个产物")
            for item in report["ages"]:
                print(f"    {item['label']:<16} {item['hours']:>6.1f} 小时前")
            print(f"  最旧与最新相差 {report['spread_hours']} 小时")
            for item in report.get("explained") or []:
                print(f"    [已解释] {item['label']}：{item['note']}")
            for item in report["findings"]:
                print(f"    [{item['label']}] {item['detail']}")
            if report["verdict"] == "ok":
                print("  每个产物的时间都与最近一次跑完的夜晚相符")
    if report["verdict"] == "unknown":
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
