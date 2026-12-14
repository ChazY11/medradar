"""Does any data lane report ok while producing nothing, night after night?

Why this is a check and not a page
----------------------------------
Round 48 put a 「连续 N 晚无新增」 marker on /sources. A marker only works if somebody looks at the page, and the failure it
describes - a source that answers 200 with an empty result - is exactly the kind that goes unnoticed. This turns it into a
verdict the self-check can print.

Two things it refuses to do
---------------------------
1. **Count a night that did not run as a stall.** A holiday, a killed run or an interrupted night is not a source that
   stopped; treating them as equal would make the check cry wolf after every break and then be ignored.
2. **Call an unmeasured step stalled.** A step with no recorded counts is reported as unmeasured, never as flat, because
   "did not measure" and "produced nothing" are different facts (the same distinction as `-1` vs `0` in the store probe).

Usage:  python tools/stall_audit.py [--dir /srv/medradar/data/radar] [--nights 3] [--json]
Exit 0 = nothing stalled, 1 = at least one stalled lane, 3 = cannot say (no ledger / no completed run).
Exit 2 is argparse's own "you called me wrong", which must stay distinguishable.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEFAULT_DIR = Path("/srv/medradar/data/radar")


def audit(directory: str | Path | None = None, *, nights: int = 3) -> dict[str, Any]:
    from medradar.radar.nightly import read

    data = read(directory or DEFAULT_DIR)
    if not data.get("available"):
        return {"verdict": "unknown", "reason": "没有夜间账本，无法判断", "stalled": [], "unmeasured": [],
                "streaks": []}
    if data.get("dry"):
        # Round 75: a rehearsal is not evidence about acquisition, so it is not evidence about a stall either. Measured:
        # three dry runs with identical counts made this tool report a stalled pipeline on a night that never really ran.
        return {"verdict": "unknown", "reason": "最近一次是演练（dry），不能用来判断停顿——等一次真实运行",
                "stalled": [], "refused": [], "unmeasured": [], "streaks": []}
    if data.get("interrupted"):
        # The latest run never reached `done`. Counting its flat steps as a stall would blame the sources for a killed job.
        return {"verdict": "unknown", "reason": "最近一次夜间任务没有跑完（没有 done 步骤），这一晚不算停顿",
                "stalled": [], "refused": [], "unmeasured": [], "streaks": []}
    deltas = data.get("deltas") or []
    if not deltas:
        return {"verdict": "unknown", "reason": "这一次运行没有记下任何计数（步骤还是只打勾），无法判断",
                "stalled": [], "refused": [], "in_sync": [], "unmeasured": [], "streaks": []}
    # Round 57: two steps are flat **by definition**, and calling them stalled sends an operator hunting a dead pipeline that is working:
    # `failure sweep` records `swept 0 · pending 0` when every product code already has an outcome (nothing left to sweep), and `maude scope`
    # writes a static company catalog that only moves when the source catalog changes. Measured tonight: both were flagged after three quiet nights,
    # in the same run that completed 38 steps and wrote 5,971 records.
    structural = {
        "failure sweep": "pending 0 表示没有待扫的——平就是对的",
        "maude scope": "公司目录是静态表，只有源目录变化才会动",
    }
    stalled = []
    in_sync: list[dict[str, Any]] = []
    refused_rows: list[dict[str, Any]] = []
    streaks = []
    for row in deltas:
        step = str(row.get("step") or "")
        streak = int(row.get("streak") or 0)
        counts = row.get("counts") or {}
        streaks.append({"step": step, "streak": streak, "counts": counts})
        if streak >= nights:
            # Round 167: a flat count with a recorded refusal is not a silent stall. Measured: `preprints` reported `stored 0 · restricted 6`
            # for five nights - Europe PMC rate-limiting, which the night itself recorded. Calling that a stall would send the operator to
            # look for a dead pipeline when the answer is already in the ledger.
            refused = int(counts.get("restricted") or 0) + int(counts.get("blocked") or 0)
            if step in structural:
                continue
            # 第 283 轮实测：`search index` 连续 11 晚 `indexed: 0` 被判成停摆——而索引是**完好的**：
            # `udi_model_fts` rows == expected == 5,258,131，0 新增正是同步完成后的正确答案。
            # 现在它自己报 `gap`：gap 为 0 说明「已同步」，不是「停了」。
            if "gap" in counts and int(counts.get("gap") or 0) == 0:
                # 第 114 轮：只看最新一晚的 gap==0 不够。history 里前几晚仍有 gap，说明索引还在追赶，
                # 不是「已同步」。只有整段 history 的 gap 都为 0 才算同步。
                # 第 702 轮：但「已同步」不等于「没被拒」。若同一晚还记下了 restricted/blocked，
                # 那它确实没有产出，必须走 refused 分支被点名，不能被 in_sync 静默吞掉。
                history = row.get("history") or []
                if all(int(h.get("gap") or 0) == 0 for h in history) and refused == 0:
                    in_sync.append({"step": step, "streak": streak, "counts": counts})
                    continue
            if refused > 0:
                refused_rows.append({"step": step, "streak": streak, "counts": counts, "refused": refused})
                continue
            stalled.append({"step": step, "streak": streak, "counts": counts})
    # Steps that ran but recorded no counts at all are named separately: not measured is not the same as flat.
    measured = {row["step"] for row in streaks}
    # Bookkeeping rows (`done`, `_start`, `skipped`) are not data lanes: listing them as "unmeasured" would bury the real
    # ones under noise and make the sentence untrue.
    bookkeeping = {"done", "_start", "skipped", "start"}
    unmeasured = sorted({str(row.get("step")) for row in (data.get("steps") or [])
                         if str(row.get("step")) not in measured
                         and str(row.get("step")) not in bookkeeping})
    stalled.sort(key=lambda item: (-item["streak"], item["step"]))
    return {
        "verdict": "stalled" if stalled else "ok",
        "reason": (f"{len(stalled)} 条在连续 {nights} 晚以上没有新增" if stalled
                   else f"没有连续 {nights} 晚无新增的管道"),
        "refused": refused_rows, "stalled": stalled, "in_sync": in_sync,
        "unmeasured": unmeasured,
        "streaks": streaks,
        "run": data.get("run"),
        "nights": nights,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", default=str(DEFAULT_DIR))
    parser.add_argument("--nights", type=int, default=3)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = audit(args.dir, nights=args.nights)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return _exit_code(result["verdict"])

    # Round 62: this block was unreachable for eight rounds. The `--json` branch was inserted above it together with a
    # top-level `return`, so the human-readable paths became dead code - the self-check called the tool without `--json`,
    # got exit 0 and an empty detail line, and the stall check never actually judged anything. Found while investigating
    # an empty `[ok  ] stall audit` line.
    if result["verdict"] == "unknown":
        print(f"  说不了：{result['reason']}")
        return _exit_code("unknown")
    if result["verdict"] == "ok":
        print(f"  {result['reason']}（对比的是上一次运行；判据：最近 {result['nights']} 次运行计数完全相同）")
        # Round 167: an excused pipeline must still be named. Holding a step out of the stall list is a judgement, and a judgement the
        # reader cannot see is the same as a step that was never checked.
        for row in result.get("refused") or []:
            counts = " · ".join(f"{key} {value}" for key, value in row["counts"].items())
            print(f"  {row['step']}: 连续 {row['streak']} 晚没有新增，但这几夜记下了被拒（{counts}）"
                  '——源在限流，不计为「悄悄停了」，但它确实没有产出')
        if result["unmeasured"]:
            print(f"  另有 {len(result['unmeasured'])} 个步骤这一轮没有记计数"
                  f"（{', '.join(result['unmeasured'][:4])}）——没测量不等于没产出")
        return _exit_code("ok")
    # The uncovered-count note goes first: this loop with its explanation is what the reader needs last, and a check whose final line
    # said "16 steps were not measured" read as if that were the finding.
    if result["unmeasured"]:
        print(f"  另有 {len(result['unmeasured'])} 个步骤没有记计数，未计入判断。")
    for row in result["stalled"]:
        counts = " · ".join(f"{key} {value}" for key, value in row["counts"].items())
        print(f"  {row['step']}: 连续 {row['streak']} 晚无新增（{counts}）")
    print("  这些步骤报告了成功，但数量一直没有变化。可能是源没有新内容，也可能是源已经停了——"
          "判据只是「最近 N 次运行的计数完全相同」，不区分这两种原因。")
    return _exit_code("stalled")


def _exit_code(verdict: str) -> int:
    # 3 for "cannot say", never 2: argparse owns 2, and conflating the two would let a mistyped argument look like an
    # honest 「说不了」 instead of a broken call (audit 24).
    return {"ok": 0, "stalled": 1, "unknown": 3}[verdict]


if __name__ == "__main__":
    raise SystemExit(main())
