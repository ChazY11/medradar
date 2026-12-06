"""Every number the group model computes is on the page, or is a named alias of one that is.

Round 272. `summary()` returned fourteen keys and `group_page` rendered nine. The four it did not were
`clearances`, `clearance_coverage`, `failures` and `patents` - all of them finished work, all of them
invisible. For a hub whose stated job is 可核查, computing a number and not printing it is the same as not
having it.

Two of the four are counts over a **slice**, and both now travel with the slice:

    clearances   1,704 of 12,537 labelers are covered by `udi_premarket`
                 (20,112 rows / 5,634 submission numbers)
    failures     matched case-insensitively since round 270; the exact-name join was dropping 40% of events
    patents      178 held within a sample of 980 from 327 assignees - so a group at 0 is absent from those
                 980, not patent-free

The patent block is also where this page gets its first link to an original document: `patent_id` goes
through `_first_party_link("patent", …)` to patents.google.com.
"""

from __future__ import annotations

import ast
import inspect
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402
from medradar.radar.pages import group_page  # noqa: E402

GROUP = SimpleNamespace(label="美敦力", english="Medtronic", note="")

PAYLOAD = {
    "group": GROUP, "available": True,
    "entities": [{"name": "MEDTRONIC, INC.", "devices": 29841}],
    "queries": [{"key": "MEDTRONIC", "studies": 1678, "reported": 1678, "fetched": 1678,
                 "complete": True, "generic": False}],
    "timeline": [{"year": "2026", "trials": 55}],
    "devices": 29841, "studies": 1682, "reported": 1678, "complete_keys": 1,
    "clearances": 268,
    "clearance_coverage": {"available": True, "rows": 20112, "submissions": 5634,
                           "covered": 1704, "labelers": 12537},
    "failures": {"total": 277123, "per": {}, "available": True},
    "patents": {"held": 178, "sample": 980,
                "queries": [{"name": "Medtronic", "reported": 0, "fetched": 0}],
                "latest": [{"patent_id": "US12697326B2", "date": "2026-08-04",
                            "title": "Methods of treating"}]},
}


def _render(**overrides) -> str:
    data = dict(PAYLOAD)
    data.update(overrides)
    return group_page(data=data)


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.split("<body")[-1]))


def test_every_summary_key_is_rendered_or_is_a_named_alias():
    tree = ast.parse(inspect.getsource(groups.summary).lstrip())
    # Round 390 moved the payload into _result so it could be memoised before returning, so the dict is no longer
    # the value of a return. The invariant is about the dict, so find it by shape rather than by position.
    dicts = [n for n in ast.walk(tree)
             if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict)
             and any(getattr(t, "id", "") == "_result" for t in n.targets)]
    assert len(dicts) == 1, "summary should build exactly one _result dict"
    keys = [k.value for k in dicts[0].value.keys if isinstance(k, ast.Constant)]
    source = inspect.getsource(group_page)
    # `entities_count` is `len(entities)`, and the verdict prints that directly.
    alias = {"entities_count"}
    missing = [k for k in keys if k not in alias
               and not re.search(r'data(\.get\(|\[)["\']%s["\']' % re.escape(k), source)]
    assert missing == [], "computed but never printed: %s" % missing


def test_the_clearance_count_carries_its_slice():
    text = _text(_render())
    assert "268" in text
    for number in ("1,704", "12,537", "20,112", "5,634"):
        assert number in text, number
    assert "不是「没有批文」" in text


def test_the_failure_count_is_the_case_insensitive_total():
    text = _text(_render())
    assert "277,123" in text


def test_a_zero_patent_count_says_which_sample_it_is_zero_of():
    text = _text(_render(patents={"held": 0, "sample": 980, "queries": [], "latest": []}))
    assert "980" in text
    assert "不是「这家没有专利」" in text


def test_the_newest_patents_link_to_the_original():
    html = _render()
    assert "patents.google.com/patent/US12697326B2" in html
    assert 'rel="noopener noreferrer"' in html


def test_an_empty_payload_does_not_crash_the_page():
    """`group_page` is also reached for a group with no coverage and no patents."""
    html = _render(clearance_coverage={}, failures={}, patents={}, clearances=0)
    text = _text(html)
    assert "批文与失效" in text and "专利" in text
    assert "0" in text
