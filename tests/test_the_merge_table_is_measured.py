r"""Ten files both lines touched - and the one that looked like a duplicate is complementary.

Round 325. `merge_plan_counts.py` reports 「改动文件 153 / 合并冲突 有」 and stops at the aggregate. Measured
per file, against merge-base `446cf060`:

    file                                  mine(+/-)     theirs(+/-)
    medradar/radar/pages.py                1328/48        385/35
    medradar/radar/groups.py                613/20        223/5
    tools/basis_check.py                    416/0         790/0
    tests/test_radar_intel_sources.py       141/4         926/1
    LEARNINGS.md                            319/0          22/0
    KNOWN_ISSUES.md                          26/14           2/0
    tools/selfcheck.py                       17/1            7/0
    medradar/radar/export.py                 15/2           27/4
    docs/radar/OPS.md                        11/1            1/0
    medradar/radar/checklist_review.py         5/0            3/1

**`basis_check.py` is the interesting one.** Round 288 I rewrote their version, on the finding that my line and
theirs had each re-derived the same tool. Measured now, the two have **diverged structurally** - mine has a
`PROBES` table, theirs has an `audit()` function - and the function inventories are complementary:

    only theirs   _cache_path _cache_load _cache_save _database_fingerprint warm    <- a cache
    only mine     _ensure_import_path _page_years _store_years _page_coverage
                  _store_coverage _page_numbers _patterns_digest                    <- 116 checks
    shared        _fetch _num _plain _store_numbers audit main

So the merge is **mine's check set plus theirs' cache**, and taking either wholesale loses half. That is a
different verdict from round 288's, and the difference is a measurement: theirs has no per-year timeline checks and
mine has no cache. Neither replaced the other after both grew.

**`pages.py` is the only genuinely hard one** - 1,376 lines against 420, often in the same function. It needs hunk
merges, and the section names the two commands whose passing is the definition of "merged": `trail_gate` exit 0 and
`group_regression` PASS.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "docs" / "radar" / "MERGE_PLAN.md"
BASE = "446cf060"


def _text() -> str:
    return PLAN.read_text(encoding="utf-8")


def _numstat(ref: str, path: str) -> tuple[int, int]:
    out = subprocess.run(["git", "diff", "--numstat", f"{BASE}..{ref}", "--", path],
                         capture_output=True, text=True, cwd=str(ROOT)).stdout.strip()
    if not out:
        return (0, 0)
    added, removed, _rest = out.split("\t", 2)
    return (int(added), int(removed))


def test_the_table_lists_all_ten_shared_files():
    """A merge table with nine rows is a merge table for nine files."""
    shared = ["KNOWN_ISSUES.md", "LEARNINGS.md", "docs/radar/OPS.md",
              "medradar/radar/checklist_review.py", "medradar/radar/export.py",
              "medradar/radar/groups.py", "medradar/radar/pages.py",
              "tests/test_radar_intel_sources.py", "tools/basis_check.py", "tools/selfcheck.py"]
    text = _text()
    section = text[text.index("## 两边都动的十个文件"):text.index("## 部署顺序")]
    missing = [name for name in shared if name not in section]
    assert missing == [], missing


def test_the_churn_numbers_still_match_the_repository():
    """The table is a reading; if the branches move, the table is wrong and should be re-measured."""
    text = _text()
    section = text[text.index("## 两边都动的十个文件"):text.index("## 部署顺序")]
    mine_added, _mine_removed = _numstat("HEAD", "tools/basis_check.py")
    line = next(l for l in section.splitlines() if "tools/basis_check.py" in l)
    assert str(mine_added) in line, (line, mine_added)


def test_basis_check_is_described_as_complementary_not_duplicated():
    """Round 288 called it a duplicate. Round 325 measured the inventories and it is not."""
    text = _text()
    section = text[text.index("## 两边都动的十个文件"):text.index("## 部署顺序")]
    assert "互补" in section
    assert "_cache_load" in section and "_page_years" in section
    assert "我的检查集 + 他们的缓存" in section


def test_the_document_says_how_to_tell_the_merge_is_done():
    text = _text()
    section = text[text.index("## 两边都动的十个文件"):text.index("## 部署顺序")]
    assert "trail_gate" in section
    assert "group_regression" in section
    assert "不是合完了" in section
