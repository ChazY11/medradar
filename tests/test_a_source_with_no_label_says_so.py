r"""A source with no label says so, instead of borrowing one that is false.

Round 376. Found by reading the status table of the brief I had just published:

    源        状态   结果
    行业媒体   ✓     10 条
    离线自测   ✓      2 条     <- the Hong Kong exchange feed, labelled 离线自测
    SEC 申报   ✓      1 条
    FDA 清关   ✓      1 条
    临床试验注册 ✓     0 条

`SOURCE_LABEL` did not contain `hkex` - the key went in this round - and the row's default was the string
「离线自测」. So a **live exchange feed that had just fetched two filings was printed as an offline self-test**.

A missing label is a missing label. The row now prints the raw key inside `<code>` and says 未命名的源, which looks
unfinished and is true, rather than a confident sentence that is false. That is the same shape as
`_group_patent_block` saying 「这台机器上没有专利表」 for a table that exists - a default filling a gap with an
assertion.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _rows(payload: dict) -> list[str]:
    html = daily._sources_block(payload)
    return [re.sub(r"<[^>]+>", "", cell).strip() for cell in re.findall(r"<tr><td>(.*?)</td>", html, re.S)]


def _payload(*sources) -> dict:
    return {"sources": list(sources), "counts": {}, "items": []}


def test_the_exchange_source_is_named():
    rows = _rows(_payload({"source": "hkex", "ok": True, "items": 2, "date_aware": True}))
    assert rows == ["港交所披露易"]


def test_no_source_is_ever_called_an_offline_self_test():
    """"离线自测" is a statement about how a row was produced. No live source produces one."""
    html = daily._sources_block(_payload(
        {"source": "hkex", "ok": True, "items": 2},
        {"source": "trial", "ok": True, "items": 0},
        {"source": "who_knows", "ok": True, "items": 1},
    ))
    assert "离线自测" not in html


def test_an_unknown_source_prints_its_key_and_says_it_has_no_name():
    rows = _rows(_payload({"source": "who_knows", "ok": True, "items": 1}))
    assert rows == ["who_knows（未命名的源）"]


def test_every_source_the_collector_has_a_label_here():
    """The two tables had already drifted from the collector once."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "daily_collect_for_label_test", ROOT / "tools" / "daily_collect.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    missing = [key for key in module.SOURCES if key not in daily.SOURCE_LABEL]
    assert missing == [], f"these sources would print without a name: {missing}"


def test_the_two_label_tables_are_the_same_table():
    assert daily.SOURCE_LABEL == daily.SOURCE_LABEL_BY_KEY
