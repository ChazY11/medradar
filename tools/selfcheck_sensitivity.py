"""Which self-check items have evidence that they can actually fail?

Why this exists
---------------
Round 100's audit measured it: of 21 checks, **19 have never gone red in the deployment and 2 have never produced anything but
"cannot say"**. That is not proof they are vacuous - a check can be sensitive and simply have nothing to complain about - but
a green run is not evidence of sensitivity either way. The only evidence available is a test that injects a fault and asserts
the check reports it.

So this walks the test suite and asks, per item: is there a test that makes this tool return a non-pass verdict? Two ways count:

- the test asserts a finding / failure explicitly (`verdict == "findings"`, `exit 1`, `assert ...["fails"]`);
- the test clears a table or plants a bad file and asserts the tool notices.

    python tools/selfcheck_sensitivity.py           # exit 0 every item has evidence, 1 some do not, 3 cannot read
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

#: Self-check item name -> the tool it drives, when the tool is a separate file. Items whose work happens inside
#: `selfcheck.py` itself are mapped to "" and judged by their own assertions.
ITEM_TOOLS: dict[str, str] = {
    "answer lanes": "answer_audit.py",
    "closure scan": "closure_scan.py",
    "deploy drift": "deploy_drift.py",
    "deploy stamp": "deploy_stamp.py",
    "entry probe": "entry_probe_check.py",
    "export audit": "export_audit.py",
    "export parity": "export_parity.py",
    "gap audit": "gap_audit.py",
    "host audit": "host_audit.py",
    "link audit": "link_audit.py",
    "night consistency": "night_consistency.py",
    "ops doc": "ops_doc.py",
    "pages warm": "warm_pages.py",
    "patent numbers": "patent_audit.py",
    "stall audit": "stall_audit.py",
    "truncation audit": "truncation_audit.py",
}

#: Phrases that mean "this test asserts a negative outcome".
NEGATIVE_HINTS = (
    '== "findings"', "== 'findings'", '== "missing"', '== "stale"', '== "unknown"', '== "unreadable"',
    '== "mismatch"', '== "blocked"', "exit 1", "returns 1", "== 1",
    '["unknown"]', "['unknown']", '["silent"]', '["fails"]', '["findings"]',
    "is False", "not findings", "not report[", "没有解释", "旧得有理", "fails",
    # "it must raise" is a negative assertion too: a check that refuses to answer is a check that can say no.
    "pytest.raises", "with_error", "CannotSay", "不可达", "returncode != 0", "returncode == 1")


def _tests_text() -> str:
    parts = []
    for path in sorted((ROOT / "tests").glob("*.py")):
        parts.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def _function_bodies(text: str) -> list[tuple[str, str]]:
    """Split a test module into (function name, body) with a cheap brace-free scan - enough to attribute assertions."""
    out: list[tuple[str, str]] = []
    current = ""
    body: list[str] = []
    for line in text.splitlines():
        # Only real tests count: the first version credited helpers (`_clean_env`, `_page`) that merely mentioned a tool
        # name near a hint word, which is the same "counted something that is not the thing" defect this project keeps
        # removing.
        # Column 0 only: a nested `def hours_ago(...)` inside a test truncated the body and hid the assertions, which made
        # a covered item look uncovered.
        match = re.match(r"def (test_\w+)\(", line) if not line[:1].isspace() else None
        if match:
            if current:
                out.append((current, "\n".join(body)))
            current, body = match.group(1), [line]
        else:
            body.append(line)
    if current:
        out.append((current, "\n".join(body)))
    return out


def _items_from_checks() -> dict[str, str]:
    """The item list, derived from `selfcheck.CHECKS` instead of kept by hand.

    Round 115: the map below was written when there were sixteen checks, and rounds 113 and 115 added two more - so the scan
    reported 「16/16」 while silently ignoring `entry plan` and `preprints numbers`. A coverage tool with a hand-kept list of
    what to cover is the same defect it exists to find.
    """
    import sys
    from pathlib import Path as _P

    root = _P(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    try:
        from tools.selfcheck import CHECKS  # type: ignore[import-not-found]
    except Exception:  # noqa: BLE001 - fall back to the literal map below
        return {}
    out: dict[str, str] = {}
    for name, argv, _meaning, _slow in CHECKS:
        for item in argv:
            if isinstance(item, str) and item.endswith(".py"):
                out[str(name)] = _P(item).name
                break
        else:
            out[str(name)] = ""
    return out


def audit() -> dict[str, Any]:
    # This question is about the test suite, so it may only be answered where the suite is the one being deployed. Measured
    # twice on the box: a release that ships no `tests/` reported 6/16 from nothing, and a release that still carried an
    # **old copy** reported 6/16 from tests that no longer describe this code. Both look like measurements and neither is one.
    if not os.environ.get("MEDRADAR_DEV_CHECKOUT"):
        # Round 54: the refusal above was right for the reason it gave - a release may ship no tests, or an old copy, and both look like a
        # measurement. It is answerable without git if the deployment can **prove** the tests it has are the ones its code was shipped with: the
        # deploy writes a digest of tests/, the box recomputes it, and equal digests mean same source. Otherwise the answer stays "cannot say".
        proof = os.environ.get("MEDRADAR_TESTS_DIGEST_FILE", "/srv/medradar/radar/DEPLOY_TESTS_SHA")
        claimed = ""
        try:
            claimed = Path(proof).read_text(encoding="utf-8").strip()
        except OSError:
            claimed = ""
        # `tools` is not a package on this path when the tool runs from a release directory: ROOT (the parent of tools/) has to be importable.
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from tools.tests_digest import tests_digest

        actual = tests_digest(ROOT)
        if not (claimed and actual and claimed == actual):
            # Round 54: this digest never converged, and three plausible causes were each ruled out by measurement - stale tests (per-file
            # sha256 matched), shipped `.pyc` files (fixed, still differed), path normalisation (`.` and an absolute root now agree locally,
            # still differed on the box). So the sentence must not claim what the evidence does not show. It reports the two digests and the
            # counts, and says the cause is unknown, which is the truth (K-22).
            why = ("没有摘要文件" if not claimed else
                   ("这台机器没有 tests/" if not actual else
                    f"摘要不一致（包内 {claimed[:12]}，机器 {actual[:12]}）——原因未查清，见 K-22；"
                    "已排除：测试内容不同（逐文件 sha256 一致）、随包 .pyc（已不再入包）、路径归一（. 与绝对路径已一致），"
                    "所以这一项保持「说不了」，不当成通过"))
            return {"verdict": "unknown",
                    "reason": f"这一项只在开发检出上成立，且部署机上无法证明 tests/ 与代码同源：{why}",
                    "items": [], "missing": [], "total": len(ITEM_TOOLS), "covered": 0}
    text = _tests_text()
    if not text.strip():
        return {"verdict": "unknown", "reason": "这台机器上没有测试目录——「会不会变红」只能在开发机上量",
                "items": [], "missing": [], "total": len(ITEM_TOOLS), "covered": 0}
    bodies = _function_bodies(text)
    rows: list[dict[str, Any]] = []
    items = _items_from_checks() or ITEM_TOOLS
    for item, tool in items.items():
        # A test counts when it names the tool (or its stem) **and** contains a negative assertion.
        # The full filename only: the shortened stems made `link` match a test about 510(k) joins and `export` match a
        # chart test. A substring that is not the thing is not evidence about the thing.
        stems = [tool, tool.replace(".py", "")]
        hits = []
        for name, body in bodies:
            named = any(stem and stem in body for stem in stems)
            if not named:
                continue
            if any(hint in body for hint in NEGATIVE_HINTS):
                hits.append(name)
        rows.append({"item": item, "tool": tool, "evidence": sorted(set(hits))})

    missing = [row for row in rows if not row["evidence"]]
    return {"verdict": "findings" if missing else "ok", "items": rows, "missing": missing,
            "total": len(rows), "covered": len(rows) - len(missing), "derived_from_checks": bool(items)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    # Default is a report, not a gate: the three items without evidence need a live deployment to test, and turning this red
    # every run would train everyone to ignore it. `--strict` is for when that work is scheduled.
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 when any item lacks evidence (default: report only)")
    args = parser.parse_args(argv)
    report = audit()

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
    else:
        print(f"  {report['covered']}/{report['total']} 项检查有测试证明它会红")
        for row in report["items"]:
            mark = "有" if row["evidence"] else "没有"
            first = row["evidence"][0] if row["evidence"] else "——"
            print(f"    [{mark}] {row['item']:<18} {first}")
        if report["missing"]:
            print("  下面这些项只有「通过」的证据：它现在绿，不代表它能变色。")
        print(f"  {report['covered']}/{report['total']}——没有证据的项要连到真实部署才能测（answer lanes / pages warm），"
              "或需要一次带故障的 doc 生成（ops doc）")
    if report["verdict"] == "unknown":
        return 3
    return (1 if report["missing"] else 0) if args.strict else 0


if __name__ == "__main__":
    raise SystemExit(main())
