#!/usr/bin/env python3
"""Run every server-only tool once, in a throwaway environment, before trusting it on the server.

Round 28. `tools/ops_snapshot.py` was written, deployed, and **first executed on the server**, where it died on a missing
`import os`. Nothing had ever run it: the full test suite does not spawn it, and the page only reads its output side. A
tool that first runs in production is a tool whose first run is unobserved.

Each case below supplies its own temp directory and fake inputs, so nothing here touches real data. A case fails when the
tool exits non-zero, prints a traceback, or writes nothing where it promised output.

    python3 tools/tool_smoke.py            # one line per tool
    python3 tools/tool_smoke.py --json     # for selfcheck
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(argv: list[str], *, cwd: Path, env: dict[str, str]) -> tuple[int, str]:
    finished = subprocess.run(argv, cwd=str(cwd), env=env, capture_output=True, text=True, timeout=120)
    return finished.returncode, (finished.stdout or "") + (finished.stderr or "")


def _cases() -> list[dict[str, object]]:
    """(name, argv builder, expected exit codes, must contain)."""
    return [
        {"name": "ops_snapshot",
         # --skip-selfcheck: selfcheck runs this smoke, and ops_snapshot runs selfcheck. Without the flag the smoke
         # re-enters the sequence it is part of and times out (measured: 60 s, first attempt).
         "build": lambda work: ([sys.executable, str(ROOT / "tools" / "ops_snapshot.py"),
                                 "--radar-dir", str(work / "radar"), "--skip-selfcheck"], work),
         "exit": (0,), "contains": "appended",
         # A missing database must yield -1 ("could not measure"), not 0 - and must not crash.
         "env": {"MEDRADAR_REFERENCE_DB": "/nonexistent/reference.db"},
         "verify": _verify_ops_snapshot},
        {"name": "tunnel_history",
         "build": lambda work: ([sys.executable, str(ROOT / "tools" / "tunnel_history.py"),
                                 "--radar-dir", str(work / "radar")], work),
         "exit": (0,), "contains": "中位",
         "seed": "tunnel"},
        {"name": "tunnel_history_missing",
         "build": lambda work: ([sys.executable, str(ROOT / "tools" / "tunnel_history.py"),
                                 "--radar-dir", str(work / "empty")], work),
         # Absence is a stated exit code, not a crash and not a zero.
         "exit": (2,), "contains": "没有地址历史"},
        {"name": "quiet_report",
         "build": lambda work: ([sys.executable, str(ROOT / "tools" / "quiet_report.py"),
                                 str(work / "quiet.jsonl")], work),
         "exit": (0,), "contains": "site(s)", "seed": "quiet"},
        {"name": "gap_audit_self_test",
         "build": lambda work: ([sys.executable, str(ROOT / "tools" / "gap_audit.py"), "--self-test"], work),
         "exit": (0,), "contains": "自测"},
    ]


def _verify_ops_snapshot(work: Path, _output: str) -> list[str]:
    """Semantic checks on what the tool wrote, not just on whether it exited.

    Round 29. Exiting 0 says nothing about the line's content, and the one distinction that matters here is
    「测不到」(-1) versus 「真的是零」(0): a counter that could not be read must never be recorded as an absence. This case
    deliberately points the database at a path that does not exist, so if the counters come back as 0 the tool is
    asserting something it does not know.
    """
    problems: list[str] = []
    path = work / "radar" / "ops_history.jsonl"
    try:
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError as error:
        return [f"没有写出快照文件：{error}"]
    if len(lines) != 1:
        problems.append(f"应当正好一行，实际 {len(lines)} 行")
    import json as _json

    try:
        row = _json.loads(lines[-1])
    except ValueError as error:
        return problems + [f"这一行不是 JSON：{error}"]
    caps = row.get("capabilities") or {}
    # The four database counters are unconditional; the file-derived ones may be absent when the file is absent, and
    # that difference is real (not built vs could not read).
    required = {"patent_applicant_rows", "patent_assignees", "trials_total", "trials_active"}
    missing = required - set(caps)
    if missing:
        problems.append(f"缺少能力计数键：{sorted(missing)}")
    for name in ("patent_applicant_rows", "patent_assignees", "trials_total", "trials_active"):
        value = caps.get(name)
        if value is None:
            continue
        if value != -1:
            problems.append(f"{name} 在数据库不可读时应为 -1（测不到），实际 {value}——它把一个未知数记成了数")
    for key in ("selfcheck_failed", "steps_ok", "steps_total"):
        if key not in row:
            problems.append(f"缺少字段 {key}")
    return problems


def _seed(work: Path, kind: str) -> None:
    radar = work / "radar"
    radar.mkdir(parents=True, exist_ok=True)
    if kind == "tunnel":
        stamps = ["2026-11-30T0%d:00:00+08:00" % hour for hour in range(1, 5)]
        (radar / "public_url_history.tsv").write_text(
            "\n".join(f"{stamp}\thttps://h{index}.app.lhr.life"
                      for index, stamp in enumerate(stamps)) + "\n", encoding="utf-8")
    elif kind == "quiet":
        (work / "quiet.jsonl").write_text(
            json.dumps({"site": "render@1", "at": "2026-11-30T00:00:00Z"}) + "\n", encoding="utf-8")


def run_all() -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    for case in _cases():
        started = time.time()
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            if case.get("seed"):
                _seed(work, str(case["seed"]))
            (work / "radar").mkdir(exist_ok=True)
            argv, cwd = case["build"](work)            # type: ignore[operator]
            env = dict(os.environ, MEDRADAR_RADAR_DIR=str(work / "radar"))
            env.update(case.get("env") or {})          # type: ignore[union-attr]
            try:
                code, output = _run(list(argv), cwd=cwd, env=env)
            except (OSError, subprocess.SubprocessError) as error:
                code, output = -1, f"{type(error).__name__}: {error}"
            # Verifying inside the block: the temp directory is gone the moment it closes, and a check that reads the
            # written file must run while the file is still there (first attempt reported a false "没有写出快照文件").
            problems: list[str] = []
            if code in case["exit"] and "Traceback" not in output and callable(case.get("verify")):
                problems = case["verify"](work, output)      # type: ignore[operator]
        ok = (code in case["exit"] and str(case["contains"]) in output
              and "Traceback" not in output and not problems)
        results.append({
            "name": case["name"],
            "status": "pass" if ok else "fail",
            "seconds": round(time.time() - started, 2),
            "expected_exit": list(case["exit"]),     # type: ignore[arg-type]
            "got_exit": code,
            # The first line of trouble is enough to act on; the full text is noise in a checklist.
            "detail": (focus := [line for line in output.splitlines()
                                 if "Error" in line or "Traceback" in line or line.strip()][-1:]),
            "output_tail": (problems or output.strip().splitlines()[-3:]),
        })
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    rows = run_all()
    failed = [row for row in rows if row["status"] == "fail"]
    if args.json:
        print(json.dumps({"total": len(rows), "failed": len(failed), "rows": rows},
                         ensure_ascii=False, indent=2))
        return 1 if failed else 0
    for row in rows:
        mark = "ok  " if row["status"] == "pass" else "FAIL"
        print(f"  [{mark}] {row['name']:<24} {row['seconds']:>5.2f}s  "
              f"exit {row['got_exit']}（期望 {row['expected_exit']}）")
        if row["status"] == "fail":
            print(f"          → {row['output_tail']}")
    print(f"  {len(rows)} 个工具，{len(failed)} 个失败")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
