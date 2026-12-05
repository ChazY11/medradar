"""Which self-check item failed, when, and how often - the part a live status cannot tell you.

A check that is green right now was possibly red an hour ago, and whoever looks next has no way to know. This keeps a
one-line record per run and answers three questions per item: when did it last pass, when did it last fail, and how many
of the last N runs were not passes.

    python tools/selfcheck.py --record        # appends one row per run to <radar>/selfcheck_history.jsonl
    python tools/selfcheck_history.py         # human summary; exit 0 clean, 1 something failed recently, 3 no history

The file is append-only and bounded by the reader (last N runs), not by a rotation job - a history that silently forgets is
the failure this project keeps removing.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

#: How many runs the summary looks at. Twenty is about a week of deploys plus the nightly.
WINDOW = 20

FIELDS = ("name", "status", "seconds", "detail")


#: Where the history goes when neither an argument nor an environment variable says otherwise. On the box this is set by
#: the service; on a workstation the default would otherwise be the server path, and the run would write to C:\srv\... and
#: report success for a file nobody will read (measured in round 87).
DEFAULT_DIR = "/srv/medradar/data/radar"


#: How a "cannot say" is classified. Order matters: the first phrase that matches wins.
REASON_RULES: tuple[tuple[str, str], ...] = (
    ("演练", "演练（dry）：没有真实运行可判"),
    ("没有夜间账本", "没有账本：这个部署还没有跑过"),
    ("没有跑完", "运行中断：账本里没有 done"),
    ("不可达", "服务不可达：网络或进程问题"),
    ("没有站外实测", "缺记录：还没人从站外测过"),
    ("读不出来", "读不出来：文件或库损坏"),
)


def _reason_class(detail: str) -> str:
    text = str(detail or "")
    for needle, label in REASON_RULES:
        if needle in text:
            return label
    return "其它原因" if text else "没有说明"


def history_path(radar_dir: str | None = None) -> Path:
    explicit = str(radar_dir or os.environ.get("MEDRADAR_RADAR_DIR") or "").strip()
    if explicit:
        return Path(explicit) / "selfcheck_history.jsonl"
    # Platform, not directory existence: the first version asked `is_dir()`, the first run created `D:\srv\...` by
    # mkdir, and every later run then believed it was on the box.
    if os.name != "nt" and Path(DEFAULT_DIR).parent.is_dir():
        return Path(DEFAULT_DIR) / "selfcheck_history.jsonl"
    # No server layout here: keep the record beside the repository instead of inventing an absolute path.
    return Path(__file__).resolve().parents[1] / "out" / "selfcheck_history.jsonl"


def record(rows: list[dict[str, Any]], radar_dir: str | None = None) -> Path:
    path = history_path(radar_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Round 132: which commit was running when this run passed. Without it, 「last time everything was green」 is a time with no
    # version attached - and a green run against a different release says nothing about the one deployed now.
    sha = ""
    try:
        import os

        # The stamp lives in the radar root (`--root /srv/medradar/radar`), while this file is four levels deeper inside
        # `releases/<tag>/tools/`. The first version looked only at the release directory and recorded an empty stamp on every
        # run, so the page could never compare a green run with the deployed commit.
        candidates = []
        env_root = os.environ.get("MEDRADAR_ROOT")
        if env_root:
            candidates.append(Path(env_root) / "DEPLOYED_SHA")
        here = Path(__file__).resolve()
        for parent in list(here.parents)[:6]:
            candidates.append(parent / "DEPLOYED_SHA")
        for stamp in candidates:
            try:
                if stamp.is_file():
                    sha = stamp.read_text(encoding="utf-8").strip()[:40]
                    if sha:
                        break
            except OSError:
                continue
    except Exception:  # noqa: BLE001 - a run that cannot read the stamp still records
        sha = ""
    entry = {
        "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sha": sha,
        "total": len(rows),
        "failed": sum(1 for row in rows if row.get("status") == "fail"),
        "unknown": sum(1 for row in rows if row.get("status") == "unknown"),
        # Round 82: the nightly recorded 「3 项失败」 on 2026-12-05 05:09 and the next morning nobody could tell **which three** - the history kept
        # counts only, so the one question worth asking about a red night was unanswerable. Names, with the one-line detail, cost nothing to keep.
        "failed_items": [{"name": str(row.get("name") or ""), "detail": str(row.get("detail") or "")[:160]}
                          for row in rows if row.get("status") == "fail"],
        "unknown_items": [{"name": str(row.get("name") or ""), "detail": str(row.get("detail") or "")[:160]}
                           for row in rows if row.get("status") == "unknown"],
        "rows": [{key: row.get(key) for key in FIELDS} for row in rows],
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return path


def summary(radar_dir: str | None = None, *, window: int = WINDOW) -> dict[str, Any]:
    path = history_path(radar_dir)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {"available": False, "runs": 0, "items": [], "reason": "还没有自检历史"}
    runs: list[dict[str, Any]] = []
    for line in lines[-window:]:
        try:
            runs.append(json.loads(line))
        except ValueError:
            continue          # a half-written line from a killed run is not a reason to fail
    if not runs:
        return {"available": False, "runs": 0, "items": [], "reason": "历史文件里没有可读的行"}

    # Round 82: the one question worth asking about last night is "which items were not pass", and the history used to answer only "how many".
    # A count cannot be acted on in the morning; a name can.
    latest = runs[-1] if runs else {}
    latest_not_pass = ([{"name": str(i.get("name") or ""), "status": "fail", "detail": str(i.get("detail") or "")[:120]}
                        for i in (latest.get("failed_items") or [])]
                       + [{"name": str(i.get("name") or ""), "status": "unknown", "detail": str(i.get("detail") or "")[:120]}
                          for i in (latest.get("unknown_items") or [])])
    if not latest_not_pass and latest.get("failed"):
        latest_not_pass = [{"name": "（旧记录只有条数，没有名字）", "status": "fail", "detail": ""}]

    items: dict[str, dict[str, Any]] = {}
    for run in runs:
        at = str(run.get("at") or "")
        for row in run.get("rows") or []:
            name = str(row.get("name") or "")
            if not name:
                continue
            entry = items.setdefault(name, {"name": name, "runs": 0, "fails": 0, "unknown": 0,
                                            "last_pass": None, "last_fail": None, "last_status": None,
                                            "last_detail": ""})
            entry["runs"] += 1
            status = str(row.get("status") or "")
            entry["last_status"] = status
            entry["last_detail"] = str(row.get("detail") or "")
            if status == "pass":
                entry["last_pass"] = at
            elif status == "fail":
                entry["last_fail"] = at
                entry["fails"] += 1
            elif status == "unknown":
                entry["unknown"] += 1
                # Round 92: "cannot say" is not one thing. An item that is unknown because the nightly has not run yet is
                # waiting; one that is unknown because it needs the network is blocked; one that is always unknown is not a
                # check at all. Counting the reasons is what makes that judgement possible.
                reason = _reason_class(entry["last_detail"])
                entry.setdefault("unknown_reasons", {})
                entry["unknown_reasons"][reason] = entry["unknown_reasons"].get(reason, 0) + 1
    # An item that is unknown in (nearly) every run cannot be judged by a maintainer: it is decoration, and the summary
    # should say so rather than leaving a wall of "说不了" to be read as caution.
    for entry in items.values():
        entry["unknown_share"] = round(entry["unknown"] / entry["runs"], 2) if entry["runs"] else 0.0
        entry["decorative"] = entry["unknown_share"] >= 0.8 and not entry["fails"]
    return {
        "available": True,
        "runs": len(runs),
        "window": window,
        "newest": str(runs[-1].get("at") or ""),
        "oldest": str(runs[0].get("at") or ""),
        "items": sorted(items.values(), key=lambda item: (-item["fails"], item["name"])),
        "latest_not_pass": latest_not_pass,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar-dir", default=None)
    parser.add_argument("--window", type=int, default=WINDOW)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = summary(args.radar_dir, window=args.window)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif not report["available"]:
        print(f"  说不了：{report['reason']}")
    else:
        print(f"  最近 {report['runs']} 次自检（{report['oldest']} → {report['newest']}）")
        # Round 82: the morning question is "which items were not pass **last time**", not "how many times each failed this week".
        for item in (report.get("latest_not_pass") or [])[:6]:
            mark = "失败" if item["status"] == "fail" else "说不了"
            print(f"    最近一次 {mark}：{item['name']}"
                  + (f" — {item['detail']}" if item.get("detail") else ""))
        for item in report["items"]:
            if not item["fails"] and not item["unknown"]:
                continue
            bits = []
            if item["fails"]:
                bits.append(f"失败 {item['fails']}/{item['runs']} 次，最近一次 {item['last_fail']}")
            if item["unknown"]:
                reasons = item.get("unknown_reasons") or {}
                detail = "、".join(f"{label} {count}" for label, count in
                                   sorted(reasons.items(), key=lambda kv: -kv[1]))
                bits.append(f"说不了 {item['unknown']} 次（{detail}）" if detail else f"说不了 {item['unknown']} 次")
                if item.get("decorative"):
                    bits.append("**这项在常态下给不出结论**")
            print(f"    {item['name']:<16} " + "；".join(bits))
        if not [i for i in report["items"] if i["fails"] or i["unknown"]]:
            print("    这段时间里每一项都是通过的")

    if not report["available"]:
        return 3
    return 1 if any(item["fails"] for item in report["items"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
