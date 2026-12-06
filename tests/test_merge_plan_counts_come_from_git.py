"""A number in a document is corrected by a person, and a person reads the document when they merge.

Round 282, re-reading `docs/radar/MERGE_PLAN.md` because the file itself says 「合并前请重新取一遍数字」. It
had aged again, for the third time:

    claim (round 93)        measured now
    80 unique commits       126
    66 changed files        100
    upstream behind 3       18
    merge-tree 无冲突        **four files conflict**

The conflicting four are `KNOWN_ISSUES.md`, `medradar/radar/groups.py`, `medradar/radar/pages.py` and
`tests/test_radar_intel_sources.py` - every one a file this branch has worked on heavily and the upstream line
has also moved. Direction of resolution, measured rather than guessed:

    groups.py       upstream 3 groups    mine 10 groups
    KNOWN_ISSUES    upstream 25 K rows   mine 35, and mine contains every number upstream has
                    (upstream's set is 1-6,7,8,9-25; mine adds 26,27,28,29,30,31,32,33,34,35)

**And a porting bug fell out of the comparison**, which is the part worth keeping: the upstream commit
`f8390c93` gives each patent denominator an `at` field - the date that number was true - and my ported
`_patents` did not have it, because I copied it out of the **deployed release**, which was cut on 2026-11-23
and predates that fix. Porting from a release misses everything the branch gained after the release was cut.
That is the third instance of the round-262 pattern with a new cause.

The durable fix is `tools/merge_plan_counts.py`: it prints the commits, files, upstream distance and whether
the merge is clean, so the plan no longer carries a number a person has to remember to correct.
"""

from __future__ import annotations

import ast
import inspect
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import merge_plan_counts as mpc  # noqa: E402
from medradar.radar import groups  # noqa: E402


def test_the_counts_tool_reports_every_number_the_plan_used_to_state():
    data = mpc.collect(upstream="feat/intel-v2", root=ROOT)
    for key in ("unique_commits", "changed_files", "upstream_ahead", "head", "merge_base", "clean_merge"):
        assert key in data, key


def test_the_counts_tool_does_not_invent_a_number_when_git_cannot_answer(tmp_path):
    data = mpc.collect(upstream="no-such-ref-anywhere", root=tmp_path)
    assert data["unique_commits"] is None, "a failed git call must not become a zero"


def test_the_plan_no_longer_hardcodes_the_pair():
    text = (ROOT / "docs" / "radar" / "MERGE_PLAN.md").read_text(encoding="utf-8")
    head = text[:4000]
    assert "80 个本分支独有 commit，66 个文件" not in head, "the stale pair is back in the head"
    assert "merge_plan_counts.py" in text, "the plan does not tell the reader how to get current numbers"


def test_the_patent_denominator_carries_its_date():
    """Round 81's fix, missed by porting from the release; the comparison with upstream is what found it."""
    source = inspect.getsource(groups._patents)
    assert '"at": at' in source
    assert "SELECT at FROM patent_query_total" in source


def test_the_page_renders_that_date_with_a_dash_when_absent():
    from medradar.radar.pages import group_page
    from types import SimpleNamespace

    group = SimpleNamespace(label="波士顿科学", english="BSX", note="", key="波士顿科学", ir_url="")
    html = group_page(data={
        "group": group, "available": True,
        "entities": [{"name": "M", "devices": 1}], "queries": [], "timeline": [],
        "devices": 1, "studies": 0, "reported": 0, "complete_keys": 0, "clearances": 1,
        "clearance_coverage": {}, "failures": {"total": 0},
        "patents": {"held": 52, "sample": 980, "latest": [],
                    "queries": [{"name": "Boston Scientific", "reported": 125037, "fetched": 10,
                                 "at": "2026-12-05T04:35:16"},
                                {"name": "Boston Scientific Scimed", "reported": 93407, "fetched": 10,
                                 "at": ""}]},
        "pma": {"numbers": 83, "available": True, "latest": []},
    })
    assert "这个数是哪天为真的" in html
    assert "2026-12-05" in html
    # tags sit between the cells; strip them before asserting the row reads as one line
    import re
    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    assert "Boston Scientific Scimed 93,407 10 —" in text, text[text.find("Boston Scientific Scimed"):][:120]
