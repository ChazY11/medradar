"""Five groups were told they had no trial search names. They had twelve, none ever harvested.

Round 296, mapping every number on the group page against `basis_check`'s seven probes. The five uncovered
figures were 「个查询名」, 「官方自报合计」, the coverage pair, the sample size and the per-year counts. Chasing
the first one found this.

`_queries` dropped a key entirely when it had no data:

    if not reported and not studies:
        continue

So a configured-but-never-run key vanished, `len(queries)` became 0, and the page fell through to a note saying
「这家还没有配置试验检索名」 - which was **false**. Measured on the production store 2026-12-05:

    group        configured keys   harvested   rendered as
    碧迪                    4           0      「还没有配置」
    雅培                    2           0      「还没有配置」
    西门子医疗               2           0      「还没有配置」
    百特                    2           0      「还没有配置」
    GE 医疗                 2           0      「还没有配置」
    波士顿科学               2           2      1 row   (NEUROMODULATION reports 0)
    史赛克                   3           1      1 row   (HOWMEDICA, WRIGHT MEDICAL never ran)

Twelve keys across five groups, never searched, and the page blamed its own configuration.

That is K-32 measured for the first time: the five groups do not lack trial data because nobody knew what to
search for - they lack it because the search was never run.

Three states now, and they do not share wording:

    no keys at all          we do not know what to search for        (the original note, still right here)
    keys, none harvested    we know, and have not                   (12 keys, 5 groups)
    keys, some harvested    the table, with 未搜过 on the missing rows

**And the verdict sentence had a second falsehood**: 「官方自报合计 0」 for a key we never asked about. The
source did not report zero; we never put the question. That number is now 未搜过 too.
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

GROUP = SimpleNamespace(label="雅培", english="Abbott", note="", key="雅培", ir_url="")


def _q(key: str, *, searched: bool, studies: int = 0) -> dict:
    return {"key": key, "studies": studies, "reported": studies, "fetched": studies,
            "complete": bool(studies), "generic": False, "recent": [], "searched": searched}


def _text(queries: list[dict]) -> str:
    html = group_page(data={
        "group": GROUP, "available": True,
        "entities": [{"name": "M", "devices": 1}], "queries": queries, "timeline": [],
        "devices": 1, "studies": sum(q["studies"] for q in queries), "reported": 0,
        "complete_keys": 0, "clearances": 7, "clearance_coverage": {},
        "failures": {"total": 34171},
        "patents": {"held": 0, "sample": 980, "queries": [], "latest": []},
        "pma": {"numbers": 114, "available": True, "latest": []},
    })
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_a_configured_but_unsearched_key_is_named():
    text = _text([_q("ABBOTT", searched=False), _q("ST JUDE MEDICAL", searched=False)])
    assert "从来没搜过" in text
    assert "ABBOTT" in text
    assert "ST JUDE MEDICAL" in text


def test_it_does_not_claim_the_group_has_no_search_names():
    """That was the false sentence: they had twelve between them."""
    text = _text([_q("ABBOTT", searched=False)])
    assert "还没有配置试验检索名" not in text


def test_its_table_row_says_unsearched_rather_than_zero():
    text = _text([_q("ABBOTT", searched=False)])
    assert "未搜过" in text
    assert "是我们没问过" in text


def test_a_group_with_no_keys_still_gets_the_original_note():
    text = _text([])
    assert "还没有配置试验检索名" in text


def test_a_searched_key_keeps_its_numbers():
    text = _text([_q("MEDTRONIC", searched=True, studies=1678)])
    assert "1,678" in text
    assert "从来没搜过" not in text


def test_the_flag_exists_on_both_paths_of_queries():
    """A key with data and a key without must both carry `searched`, or the page cannot tell them apart."""
    import inspect
    from medradar.radar import groups
    source = inspect.getsource(groups._queries)
    assert source.count('"searched"') == 2, source.count('"searched"')
