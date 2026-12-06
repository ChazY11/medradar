"""One label was covering two halves of the device record, and the number was only the smaller one.

Round 274. The group page printed 「批文 <b>268</b> 个批文号」 from `udi_premarket`, and measured on the
production store **all 268 start with K** - not one is a PMA. 「批文」 reads as the whole approval record, so
the page was reporting the 510(k) half and calling it the whole.

The split, measured 2026-12-05 through the branch code:

    group            510(k)      PMA
    美敦力               268      102
    强生                 85       57
    波士顿科学              0       83     <- the old page said 「批文 0」
    捷迈邦美             297        9
    史赛克               88       12
    碧迪                 16       12
    雅培                  7      114     <- the old page said 「批文 7」
    西门子医疗             28       28
    百特                  1        6
    GE 医疗               8        6

Two of the ten were off by more than an order of magnitude in the direction that matters: Boston Scientific
looked like it had no approvals at all and has 83 PMAs; Abbott looked like a small filer and has 114.

**Rows are not records here either.** Medtronic has 12,971 `pma_approval` rows and **99** distinct numbers -
wait, 102 through the group patterns, because `%COVIDIEN%` adds 3 - because an approval is amended under one
number many times. The comparable figure to 268 is the distinct-number count, not the row count.

The match uses the same `entity_patterns` as everything else: PMA applicant names are a fourth vocabulary and
the patterns already fit it (`%MEDTRONIC%` 99, `%DEPUY%` 12, `%ETHICON%` 21, `%BOSTON SCIENTIFIC%` 83).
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

GROUP = SimpleNamespace(label="雅培", english="Abbott", note="")


def _payload(**overrides) -> dict:
    data = {
        "group": GROUP, "available": True,
        "entities": [{"name": "ST. JUDE MEDICAL", "devices": 100}],
        "queries": [], "timeline": [], "devices": 100, "studies": 0, "reported": 0,
        "complete_keys": 0, "clearances": 7, "clearance_coverage": {},
        "failures": {"total": 0}, "patents": {"held": 0, "sample": 980},
        "pma": {"numbers": 114, "available": True,
                "latest": [{"pma_number": "P220013", "date": "2026-11-19"}]},
    }
    data.update(overrides)
    return data


def _text(**overrides) -> str:
    html = group_page(data=_payload(**overrides))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.split("<body>")[-1]))


def test_the_two_halves_are_named_separately():
    text = _text()
    assert "510(k)" in text and "PMA" in text


def test_both_counts_print():
    text = _text()
    assert "7" in text and "114" in text


def test_a_pma_number_links_to_its_approval():
    html = group_page(data=_payload())
    assert "cfPMA/pma.cfm?id=P220013" in html


def test_an_unreadable_pma_table_says_which_half_is_missing():
    text = _text(pma={"numbers": 0, "latest": [], "available": False})
    assert "PMA 这一半是空的" in text
    assert "不是它没有" in text


def test_pma_is_counted_over_distinct_numbers_not_rows():
    source = inspect.getsource(groups._pma)
    assert "COUNT(DISTINCT pma_number)" in source
    assert "12,971" in (groups._pma.__doc__ or ""), "the row-vs-record measurement is the justification"


def test_pma_reuses_the_entity_patterns():
    """A fourth vocabulary, and the patterns already fit it."""
    source = inspect.getsource(groups._pma)
    assert "group.entity_patterns" in source
    assert "UPPER(applicant) LIKE" in source


def test_summary_carries_the_pma_block():
    source = inspect.getsource(groups.summary)
    assert '"pma": _pma(store, group)' in source
