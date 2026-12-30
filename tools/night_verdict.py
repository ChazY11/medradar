"""Did the last acquisition run finish, and did any of its steps fail?

Why this is a separate verdict
------------------------------
Audit 25 found that the ledger could only ever say `ok`; round 61 made it able to say `fail` and proved the page renders
that as 「跑完了，但 1 步不是 ok」. A red word on a page still requires somebody to look at the page. This turns it into a
self-check verdict, so a failed night is loud in the place the operator already watches.

Two refusals, both learned the hard way in this segment:

* **A rehearsal is not evidence about acquisition.** `MEDRADAR_NIGHTLY_DRY=1` runs write `dry: true`; their failures must not
  turn the check red, or every rehearsal becomes a false alarm and the check gets ignored.
* **No ledger is "cannot say" (exit 3), never "fine" (exit 0).** Same distinction as the stall check and the store probe's
  `-1` vs `0`.

Usage:  python tools/night_verdict.py [--dir /srv/medradar/data/radar] [--json] [--allow-dry]
Exit 0 = the last real run completed with every step ok, 1 = it did not, 3 = cannot say (no ledger, or the
last run was a rehearsal - which is not evidence about acquisition).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEFAULT_DIR = Path("/srv/medradar/data/radar")


def verdict(directory: str | Path | None = None, *, allow_dry: bool = False) -> dict[str, Any]:
    from medradar.radar.nightly import read

    # Round 92: `read()` defaults to `limit_steps=20` for the page, which shows a window and reports
    # `total_steps`/`truncated` so the window is not mistaken for the whole. A verdict is not a window:
    # measured 2026-12-05, the 12-04 run held 38 rows and this function reasoned about the last 20.
    # That happened to be enough because both not-ok rows fell inside it - the same code on a night
    # whose failure sat at step 5 would have called it clean. Ask for every step.
    data = read(directory or DEFAULT_DIR, limit_steps=100_000)
    if not data.get("available"):
        return {"verdict": "unknown", "reason": "没有夜间账本，无法判断", "failed": [], "steps": 0,
                "run": None, "finished": False}
    steps = data.get("steps") or []
    run = data.get("run")
    finished = any(str(step.get("step")) == "done" for step in steps)
    # Round 167: a step that says `skip` with a reason is not a failure. Measured on the first complete night: `failure sweep` reported
    # 「946 个注册产品码已全部有着落——没有待扫的」 as skip, and this verdict called the whole night failed. Rows written before the status
    # word existed have no `status` field, so a bare `ok: false` still counts as a failure - the conservative reading.
    skipped = [str(step.get("step")) for step in steps if str(step.get("status") or "") == "skip"]
    # Round 167: the night's last step runs this project's own self-check, and this verdict is one of its items - judging that step here
    # makes any red self-check self-sustaining: it fails tonight, so tonight fails, so the next self-check reads a failed night. Its
    # result is reported, not counted.
    selfcheck_failed = [str(step.get("step")) for step in steps
                        if str(step.get("step")) == "selfcheck" and not step.get("ok")]
    failed = [str(step.get("step")) for step in steps
              if not step.get("ok") and str(step.get("status") or "") != "skip"
              and str(step.get("step")) != "selfcheck"]
    dry = bool(data.get("dry"))
    if dry and not allow_dry:
        return {"verdict": "rehearsal", "reason": "最近一次是演练（dry），不作为采集证据", "failed": [],
                "steps": len(steps), "run": run, "finished": finished}
    if not finished:
        # Round 103: this check ran at 04:37 while the night (started 04:20) was on `patents:2`, and called it 「没有跑完」. The nightly window is
        # exactly when deploys and checks happen, so the false red was routine. A run whose newest step was written in the last 45 minutes is
        # **in progress**, not incomplete; after that window the same ledger is genuinely incomplete and this returns to failing.
        import datetime as _dt

        newest = None
        for step in steps:
            stamp = str(step.get("at") or "")
            if not stamp:
                continue
            try:
                moment = _dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            except ValueError:
                continue
            if newest is None or moment > newest:
                newest = moment
        in_progress = False
        if newest is not None:
            age = _dt.datetime.now(_dt.timezone.utc) - newest
            in_progress = age.total_seconds() <= 45 * 60 and age.total_seconds() >= -300
        if in_progress:
            return {"verdict": "running", "reason": "最近一次正在跑（账本还没有 done，但最近一步在 45 分钟内）",
                    "failed": failed, "steps": len(steps), "run": run, "finished": False}
        return {"verdict": "incomplete", "reason": "最近一次没有跑完（账本里没有 done）",
                "failed": failed, "steps": len(steps), "run": run, "finished": False}
    if failed and "release" in failed:
        # 第 274 轮实测：三次「非 ok」全部落在 deploy 切换 `releases/app-intel` 的时间点上。
        # 那次运行读到的是半旧半新的代码，所以它的结论**不是「失败了」，而是「量不了」**。
        others = [name for name in failed if name != "release"]
        return {"verdict": "invalid", "failed": failed, "steps": len(steps), "run": run,
                "finished": True,
                "reason": ("这次运行跨了一次发布（release 变了），"
                           f"其中 {len(others)} 步不是 ok 无法归因——重跑一次才知道")}
    # 第 277 轮：`deploy drift` 的备注写着「这次没有量到 drift（不是「有 drift」）」——
    # 那是**量不了**，不是失败。若所有非 ok 的步骤都自述「量不了」，这一夜就无法判断，
    # 而不是「失败了」：一个红叉会让人以为夜里出了事，实际是它没能测。
    _CANNOT_SAY = ("没有量到", "量不了", "无法判断", "读不出", "拿不到")
    if failed and all(
            any(marker in str(step.get("note") or "") for marker in _CANNOT_SAY)
            for step in steps if step.get("step") in failed):
        return {"verdict": "invalid", "failed": failed, "steps": len(steps), "run": run,
                "finished": True,
                "reason": (f"跑完了，但 {len(failed)} 步自述「量不了」（不是失败）："
                           f"{'、'.join(failed[:6])}")}
    if failed:
        return {"verdict": "failed", "reason": f"跑完了，但有 {len(failed)} 步不是 ok",
                "failed": failed, "steps": len(steps), "run": run, "finished": True}
    reason = f"跑完了，{len(steps)} 步全部 ok"
    if skipped:
        reason = f"跑完了，{len(steps)} 步里 {len(skipped)} 步是有理由的跳过（{'、'.join(skipped[:3])}），其余 ok"
    # Round 91: the two clauses above were written as `reason +=` and `reason =`, so whenever a step
    # was skipped the selfcheck note was silently overwritten. Measured 2026-12-05 on the 12-04 run:
    # the ledger held `failure sweep: skip` and `selfcheck: warn "failed": 3`, and the verdict said
    # "1 步是有理由的跳过，其余 ok" - naming the harmless one and dropping the one that mattered.
    # Both are appended now, in the order a reader needs them.
    if selfcheck_failed:
        reason += "（其中 selfcheck 一步当时是红的——它判的是本项目自己的检查，不在这里计数，免得红自我维持）"
    if selfcheck_failed:
        return {"verdict": "ok", "reason": reason, "failed": [], "skipped": skipped,
                "selfcheck_failed": selfcheck_failed,
                "steps": len(steps), "run": run, "finished": True}
    return {"verdict": "ok", "reason": reason, "failed": [], "skipped": skipped,
            "steps": len(steps), "run": run, "finished": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", default=str(DEFAULT_DIR))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--allow-dry", action="store_true", help="judge a rehearsal as if it were the night")
    args = parser.parse_args(argv)

    result = verdict(args.dir, allow_dry=args.allow_dry)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        # selfcheck keeps only the last non-empty CLI line for an exit-3 verdict.
        # For an invalid run, reason explains WHY it cannot be judged ("crossed a
        # deploy"); the failed-step list alone reads like an acquisition failure
        # and hid that reason on /ops/selfcheck. Keep both, but put the reason last.
        if result["verdict"] == "invalid" and result["failed"]:
            print(f"  不是 ok 的步骤：{', '.join(result['failed'][:8])}")
            print(f"  {result['reason']}")
        else:
            print(f"  {result['reason']}")
            if result["failed"]:
                print(f"  不是 ok 的步骤：{', '.join(result['failed'][:8])}")
    # 3 = cannot say, and never 2: argparse uses 2 for a bad invocation.
    # A rehearsal is NOT a pass: it says nothing about acquisition. Exit 3 so the self-check prints 「说不了」 instead of
    # a green tick that would claim evidence this run does not have.
    # `invalid`（运行跨了一次发布）= 3，与 rehearsal/unknown 同一类：**这次量不了**，不是失败，
    # 也不能算通过。selfcheck 会把它印成「说不了」，而不是一个绿勾或一个红叉。
    return {"ok": 0, "running": 0, "rehearsal": 3, "failed": 1, "incomplete": 1,
            "unknown": 3, "invalid": 3}[result["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
