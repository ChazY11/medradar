"""980 patents is not a sample of the industry; it is a sample of spine surgery.

Round 294. The patent block said 「名称族合计，在库里 980 件这个样本之内」 - how big the sample is, and nothing
about what is in it. What is in it decides who can appear at all. Measured on the production store 2026-12-05:

    980 patents · 327 assignees · patent_date 2005-08-25 .. 2026-09-09

    the ten largest assignees, every one a spine or orthopaedics company:
        Biomet Orthopedics, LLC          120
        MEDTRONIC SOFAMOR DANEK, INC.    120
        DEPUY SPINE, LLC                 104
        ORTHOFIX SRL                      81
        Choice Spine, LP                  80
        ORTHOPEDIATRICS CORP.             80
        Synthes GmbH                      80
        DePuy Synthes Products, Inc.      41
        GLOBUS MEDICAL, INC.              40
        MEDTRONIC, INC.                   40

    **662 of 980 (68%)** sit under an assignee whose NAME contains SPINE, ORTHO, SYNTHES, BIOMET or
    SOFAMOR - an internal count, no outside knowledge needed
    the six largest alone are **498 of 980 (51%)**

So a group at 0 is usually a group that does not sell spine implants. 雅培 / 西门子医疗 / GE 医疗 are all 0
here and none of them competes in that segment; the page listed them as 0 beside 捷迈邦美's 157 and 强生's 219
with no way to tell which of the two meanings applied.

The block now names the segment and carries those numbers. The old zero-case sentence (「不在这 980 件里，不是
这家没有专利」) stays - it answers "is it zero?"; the new one answers "zero of what?".
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import group_page  # noqa: E402

GROUP = SimpleNamespace(label="雅培", english="ABT", note="", key="雅培", ir_url="")


def _text(held: int = 0, sample: int = 980) -> str:
    html = group_page(data={
        "group": GROUP, "available": True,
        "entities": [{"name": "M", "devices": 1}], "queries": [], "timeline": [],
        "devices": 1, "studies": 0, "reported": 0, "complete_keys": 0, "clearances": 7,
        "clearance_coverage": {}, "failures": {"total": 34171},
        "patents": {"held": held, "sample": sample, "queries": [], "latest": []},
        "pma": {"numbers": 114, "available": True, "latest": []},
    })
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_block_names_the_segment():
    text = _text()
    assert "脊柱与骨科" in text
    assert "不是全行业的随机样本" in text


def test_it_carries_the_measured_composition():
    text = _text()
    assert "662" in text
    assert "68%" in text
    assert "498" in text
    assert "51%" in text


def test_it_names_the_assignees_a_reader_can_check():
    text = _text()
    for name in ("Biomet", "Sofamor Danek", "DePuy Spine", "Orthofix"):
        assert name in text, name


def test_it_says_what_a_zero_means_in_this_segment():
    text = _text()
    assert "不做脊柱植入物" in text
    assert "不意味着它没有专利" in text


def test_the_old_zero_sentence_survives():
    """The two sentences answer different questions: "is it zero?" and "zero of what?"."""
    text = _text()
    assert "不在这 980 件里" in text


def test_no_sample_no_composition_sentence():
    text = _text(held=0, sample=0)
    assert "脊柱与骨科" not in text
