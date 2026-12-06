"""A zero has to be explained where it appears, not in a footnote under the card.

Round 275. `udi_premarket` covers 1,704 of 12,537 labelers, and Boston Scientific's six DUNS are all outside
it - measured 2026-12-05, every one returns 0 clearances there while the group holds **83** PMA numbers:

    021717889  BOSTON SCIENTIFIC CORPORATION                   11,596 devices   prep = 0
    824951958  BOSTON SCIENTIFIC NEUROMODULATION CORPORATION      727 devices   prep = 0
    106295384  BOSTON SCIENTIFIC CORPORATION                      483 devices   prep = 0
    859807815  Boston Scientific Cardiac Diagnostic Technolog       37 devices   prep = 0
    831630103  BOSTON SCIENTIFIC CORPORATION                       12 devices   prep = 0
    144989073  Boston Scientific Corporation                         7 devices   prep = 0

The old page said 「批文 0」 with a coverage sentence at the bottom of the card. A reader who stops at the first
clause has read "this company has no clearances", which is false. The reason now sits where the zero is:

    510(k) 批文 0 个批文号（法人去重合计）——这家的法人不在我们抓到的那 1,704 家里，不是它没有 510(k)。

And the 510(k) half finally has its own sample. `udi_premarket` holds **K numbers only** - Medtronic's 268 are
all `K...` - so these link through `_first_party_link("clearance", …)` to `cfPMN/pmn.cfm?ID=`, the fourth
first-hand shape on these pages after patents (272), NCT (273) and PMA (274).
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

GROUP = SimpleNamespace(label="波士顿科学", english="Boston Scientific", note="")


def _payload(**overrides) -> dict:
    data = {
        "group": GROUP, "available": True,
        "entities": [{"name": "BOSTON SCIENTIFIC CORPORATION", "devices": 11596}],
        "queries": [], "timeline": [], "devices": 11596, "studies": 0, "reported": 0,
        "complete_keys": 0, "clearances": 0, "clearance_coverage": {},
        "clearance_sample": [], "failures": {"total": 0},
        "patents": {"held": 52, "sample": 980},
        "pma": {"numbers": 83, "available": True, "latest": []},
    }
    data.update(overrides)
    return data


def _text(**overrides) -> str:
    html = group_page(data=_payload(**overrides))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.split("<body>")[-1]))


def test_a_zero_clearance_count_says_which_slice_it_is_zero_of():
    text = _text()
    assert "1,704" in text
    assert "不是它没有 510(k)" in text


def test_a_nonzero_count_does_not_carry_the_zero_explanation():
    text = _text(clearances=268, clearance_sample=[{"submission_number": "K171979"}])
    assert "不是它没有 510(k)" not in text


def test_the_510k_sample_links_to_the_clearance():
    html = group_page(data=_payload(clearances=268,
                                    clearance_sample=[{"submission_number": "K171979"}]))
    assert "cfPMN/pmn.cfm?ID=K171979" in html


def test_a_group_with_no_sample_prints_no_dangling_label():
    text = _text(clearances=268, clearance_sample=[])
    assert "510(k)" in text
    assert "样本（可点开）：；" not in text


def test_the_sample_helper_returns_k_numbers_from_premarket():
    source = inspect.getsource(groups._clearance_sample)
    assert "udi_premarket" in source
    assert "submission_number" in source
    doc = groups._clearance_sample.__doc__ or ""
    assert "K" in doc and "pma_approval" in doc, "the K-only measurement must be recorded"


def test_summary_carries_the_clearance_sample():
    source = inspect.getsource(groups.summary)
    assert '"clearance_sample": _clearance_sample(store, group)' in source
