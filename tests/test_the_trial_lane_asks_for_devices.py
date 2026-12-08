r"""The trial lane belongs to a device product, so a drug trial is not a signal it may carry.

Round 525. Measured 2026-12-09 on the day's brief: two `trial` items, and only one was a device —

    Comparison of Monitoring Systems During Sleep            device
    Amimestrocel phase II/III in diabetic nephropathy        cell therapy

**Measured against the ClinicalTrials v2 API without a filter: 4 of the newest 5 studies were `DRUG`.** The lane was
`pageSize=50` of everything registered, so the device content was whatever fraction of the registry happened to be
device that day.

With `AREA[InterventionType]DEVICE` the newest five were **5 of 5 device**, and the live lane returned **10 device
studies** where it used to return ten of which most were drugs.

**The two conditions go in one `filter.advanced` joined by AND, and that was measured the hard way.** A first attempt
appended a second `filter.advanced` parameter; the API answered **HTTP 400**, which at 07:00 would have taken the whole
lane down and shown a failed source rather than a wrong one. The working form is a single encoded expression.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

SOURCE = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
BODY = SOURCE[SOURCE.index("def source_clinicaltrials("):]
BODY = BODY[:BODY.index("\ndef ")]


def test_the_lane_asks_for_devices():
    assert "AREA[InterventionType]DEVICE" in BODY


def test_the_two_conditions_are_anded_in_one_parameter():
    """A second ilter.advanced answered HTTP 400 when measured; the AND form is the one that works.

    Asserted against the assignment itself rather than by counting the string in the function: the comment that records
    the 400 contains the word twice, so a count says nothing about the URL.
    """
    url_line = next(ln for ln in BODY.splitlines()
                    if ln.strip().startswith('url = ("https://clinicaltrials.gov'))
    assert 'filter.advanced=' in url_line
    joined = BODY[BODY.index('url = ("https://clinicaltrials.gov'):]
    joined = joined[:joined.index(chr(10) * 2)]
    assert 'AND AREA[InterventionType]DEVICE' in joined
    assert 'StudyFirstPostDate' in joined


def test_the_date_window_survives_the_change():
    """The lookback is the reason a Monday brief carries Friday's registrations; it must not be replaced."""
    assert "StudyFirstPostDate" in BODY
    assert "TRIAL_LOOKBACK_DAYS" in BODY


def test_the_expression_is_url_encoded():
    """The brackets are glob characters to curl and reserved to some proxies; the API accepts them encoded."""
    assert "urllib.parse.quote" in BODY
    assert "import urllib.parse" in SOURCE
