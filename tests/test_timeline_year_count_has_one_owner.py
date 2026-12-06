"""The two lines fixed the same four defects; the only behavioural difference was one default.

Round 285. Round 284 found that five of the twelve commits on the deployed line are fixes this branch
independently re-derived. This round compared the four `groups.py` functions line by line, ignoring comments
and re-wrapping, to see whether one version is better or they are the same fix twice:

    function        theirs   mine   differing code lines   what the difference is
    _entities        50      62     31                     docstring only
    _timeline        19      34     22                     docstring + `years: int = 6` vs 8
    _patents         48      96     51                     docstring only
    _union_totals    27      35     20                     docstring + line wrapping of the same SQL

So they are the same fixes, and **the one real difference is the timeline's default year count**. The
deployed page renders **6** year cells (2027..2022); this branch renders 8 (2027..2020).

**And comparing them found a coupling worth removing**: the page sliced `_timeline[:8]` while the model
defaulted to 8 - two places holding one number, and only one of them a decision. `TIMELINE_YEARS` is now a
named constant in `groups.py` and the page renders whatever the model returns. Six and eight are both fine;
what matters is that the number is chosen in one place, which is also what makes this merge conflict a
one-line resolution instead of a judgement call.
"""

from __future__ import annotations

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

GROUP = SimpleNamespace(label="美敦力", english="Medtronic", note="", key="美敦力", ir_url="")


def _payload(years: list[dict]) -> dict:
    return {
        "group": GROUP, "available": True,
        "entities": [{"name": "M", "devices": 1}], "queries": [], "timeline": years,
        "devices": 1, "studies": 0, "reported": 0, "complete_keys": 0, "clearances": 1,
        "clearance_coverage": {}, "failures": {"total": 0},
        "patents": {"held": 1, "sample": 980, "queries": [], "latest": []},
        "pma": {"numbers": 1, "available": True, "latest": []},
    }


def test_the_year_count_is_a_named_constant():
    assert hasattr(groups, "TIMELINE_YEARS")
    assert isinstance(groups.TIMELINE_YEARS, int)
    source = inspect.getsource(groups._timeline)
    assert "years: int = TIMELINE_YEARS" in source


def test_the_page_no_longer_slices_the_timeline():
    """Two places holding one number is how they drift apart."""
    source = inspect.getsource(group_page)
    assert "_timeline[:8]" not in source, "the page is slicing the timeline again"
    assert "for item in _timeline)" in source


def test_the_page_renders_every_year_the_model_returns():
    years = [{"year": str(2020 + i), "trials": i + 1} for i in range(8)]
    html = group_page(data=_payload(years))
    for item in years:
        assert item["year"] in html, item["year"]


def test_a_shorter_timeline_is_rendered_as_given():
    years = [{"year": "2026", "trials": 3}, {"year": "2025", "trials": 2}]
    html = group_page(data=_payload(years))
    assert "2026" in html and "2025" in html
    assert "2024" not in html
