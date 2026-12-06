"""A skipped step must not hide a red one, and a display window must not bound a verdict.

Round 91, measured on the box 2026-12-05. The 12-04 nightly ledger held two rows that were not `ok`:

    failure sweep   ok=False  status=skip   "946 个注册产品码已全部有着落——没有待扫的"
    selfcheck       ok=False  status=warn   "failed": 3 项失败

`night_verdict.verdict()` correctly excludes both from `failed` - a reasoned skip is not a failure, and
a self-check that counts its own red is self-sustaining. But the two sentences that explain the
exclusions were written as:

    reason = "... 步全部 ok"
    if selfcheck_failed:  reason += "（其中 selfcheck 一步当时是红的…）"
    if skipped:           reason =  "... 步里 N 步是有理由的跳过…"      <- overwrites

so a night that had *both* reported only the harmless one:

    跑完了，20 步里 1 步是有理由的跳过（failure sweep），其余 ok

The count was right; the explanation was gone, and the verdict stayed green either way - which is the
harder kind of error to notice.

Round 92 found the second half: `nightly.read()` defaults to `limit_steps=20` because the page shows a
window, and it reports `total_steps`/`truncated` so the window is not mistaken for the whole. The verdict
used that window too. On the 12-04 run that happened to be enough, because both not-ok rows fell inside
it; a failure at step 3 followed by thirty healthy steps would have been called clean.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import night_verdict  # noqa: E402


def _write_ledger(directory: Path, steps: list[dict]) -> None:
    run = "2026-12-04T20:32:43+00:00"
    lines = [json.dumps({"run": run, "step": "_start", "ok": True})]
    for step in steps:
        row = {"run": run}
        row.update(step)
        lines.append(json.dumps(row))
    lines.append(json.dumps({"run": run, "step": "done", "ok": True}))
    (directory / "nightly.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_a_skip_and_a_red_selfcheck_both_appear_in_the_reason(tmp_path):
    _write_ledger(tmp_path, [
        {"step": "counts", "ok": True, "status": "ok"},
        {"step": "failure sweep", "ok": False, "status": "skip",
         "note": "946 个注册产品码已全部有着落——没有待扫的"},
        {"step": "selfcheck", "ok": False, "status": "warn", "note": '"failed": 3 项失败'},
    ])

    result = night_verdict.verdict(tmp_path)
    assert result["verdict"] == "ok", result
    assert result["failed"] == []
    assert result["skipped"] == ["failure sweep"]
    assert "failure sweep" in result["reason"]
    assert "selfcheck" in result["reason"], result["reason"]
    assert result["selfcheck_failed"] == ["selfcheck"]


def test_a_red_selfcheck_without_a_skip_still_explains_itself(tmp_path):
    _write_ledger(tmp_path, [
        {"step": "counts", "ok": True, "status": "ok"},
        {"step": "selfcheck", "ok": False, "status": "warn", "note": '"failed": 3 项失败'},
    ])

    result = night_verdict.verdict(tmp_path)
    assert result["verdict"] == "ok", result
    assert "selfcheck" in result["reason"]
    assert result["selfcheck_failed"] == ["selfcheck"]


def test_a_clean_night_says_so_without_extra_clauses(tmp_path):
    _write_ledger(tmp_path, [
        {"step": "counts", "ok": True, "status": "ok"},
        {"step": "selfcheck", "ok": True, "status": "ok"},
    ])

    result = night_verdict.verdict(tmp_path)
    assert result["verdict"] == "ok", result
    assert "selfcheck" not in result["reason"]
    assert result.get("selfcheck_failed", []) == []


def test_a_failure_outside_the_page_window_still_fails_the_verdict(tmp_path):
    """The verdict must read every step, not the window the page displays."""
    steps = [{"step": "counts", "ok": False, "status": "fail"}]
    steps += [{"step": "step%02d" % index, "ok": True, "status": "ok"} for index in range(30)]
    _write_ledger(tmp_path, steps)

    result = night_verdict.verdict(tmp_path)
    assert result["failed"] == ["counts"], result
    assert result["verdict"] == "failed"
    assert result["steps"] == 32, "the verdict saw only a window: %r" % (result["steps"],)
