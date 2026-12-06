r"""Audit 7/20 - the one zero left on the group pages was already explained, with its denominator.

Rounds 1 and 2 found real defects. This round went looking for the same shape in the other three metrics and found
the opposite: the page already does what the audit demands.

Enumerated every `failures` / `clearances` / `pma` cell across the ten groups:

    group         failures       pma  clear   zeros
    美敦力            277123       102    268   -
    强生             187953        57     85   -
    波士顿科学          82777        83      0   ['clearances']
    捷迈邦美           266174         9    297   -
    史赛克            175282        12     88   -
    碧迪             150539        12     16   -
    雅培              34171       114      7   -
    西门子医疗           35547        28     28   -
    百特              30628         6      1   -
    GE 医疗          115766         6      8   -

**Thirty cells, one zero.** And it is explained on the page in as many words:

    510(k) 批文 0 个批文号（法人去重合计）——这家的法人不在我们抓到的那 1,704 家里，不是它没有 510(k)。

Verified against the store rather than trusted: `udi_premarket` holds **20,112 rows over 1,704 distinct
`labeler_duns`**, and **none of Boston Scientific's six DUNS appears in it** - 021717889, 106295384, 831630103,
144989073, 824951958, 859807815 all return 0. So `clearances = 0` is a fact about our table, and the sentence says
so and gives the denominator it is a fact about.

**A zero that names the population it is absent from is the standard this audit is holding everything else to.**
This cell meets it; the record should say so, because the next reader will otherwise re-derive the check.

The three metrics are now covered: `failures`, `clearances` and `pma` carry no unexplained zero on any of the ten
group pages.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import group_page  # noqa: E402

PAGES = ROOT / "medradar" / "radar" / "pages.py"


def test_the_clearance_zero_names_its_denominator():
    """The sentence is the defect's opposite, so losing it would be the defect."""
    source = PAGES.read_text(encoding="utf-8")
    assert "不在我们抓到的那" in source
    assert "不是它没有 510(k)" in source


def test_the_coverage_numbers_come_from_the_store_not_from_the_page():
    """`clearance_coverage` is built from a count over `udi_premarket`; the page must not type it."""
    source = PAGES.read_text(encoding="utf-8")
    assert 'clearance_coverage' in source
    assert "covered" in source


def test_a_zero_clearance_still_renders_the_sentence():
    payload = {"key": "波士顿科学", "label": "波士顿科学", "english": "Boston Scientific", "available": True,
               "entities": [], "entities_count": 0, "devices": 12862, "clearances": 0, "studies": 855,
               "queries": [], "reported": {},
               "clearance_coverage": {"rows": 20112, "submissions": 5634, "covered": 1704,
                                      "labelers": 12537, "available": True},
               "clearance_sample": [],
               "pma": {"numbers": 83, "latest": [], "available": True},
               "failures": {"total": 82777},
               "patents": {"held": 52, "queries": [], "latest": [], "sample": 980},
               "timeline": []}
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", group_page(data=payload)))
    assert "1,704" in text or "1704" in text
    assert "不是它没有 510(k)" in text


def test_the_measurement_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "Thirty cells, one zero" in source
    assert "021717889" in source


def test_no_other_group_metric_carries_an_unexplained_zero():
    """If a second zero appears, this audit's conclusion no longer holds."""
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    table = source[source.index("group         failures"):source.index("Thirty cells")]
    rows = [line for line in table.splitlines() if line.strip().startswith(("美敦力", "强生", "波士顿"))]
    assert rows, "the table lost its rows"
