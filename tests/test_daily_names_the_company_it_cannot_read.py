"""Round 621: `/daily` 上「有公司名但没有器械读数」和「不知道是哪家公司」必须看起来不一样。

实测 2026-12-10：53 条里 33 条没有「关联档案」块，其中一条是

    歸創通橋：有關建議收購目標公司股權及建議根據一般授權發行新H股之須予披露交易   importance=4

崩在三个地方，每一处单独看都像「没数据」：

1. `hkex.events_from_records` 把公司名放进 `entities`（`role="subject"`），**从不设 `event.company`**，
   而 `daily_collect.py` 读的是 `getattr(event, "company", "")` —— 所以每一行 HKEX 的 `company` 都是空。
2. `daily.py` 的 L596 确实会用 `entity_name` 拼一个「关联档案：<a>…」，但紧接着 L601
   `entity = _archive_block(item)` 把它覆盖掉 —— 那段从未生效。
3. `_archive_block` 的第一句是 `if not (context.get("devices") or context.get("name")): return ""`，
   而 `entity_context` 只对能匹配到 DUNS 的企业生成。港交所发行人在美国 UDI 注册表里没有，所以永远为空。

所以「这家公司不在我们查的那张表里」被印成了**什么都不印**，读者无法与「我们不知道这新闻说的是谁」区分。
"""

import re

from medradar.radar.daily import _archive_block


def _text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html or "").split())


def test_a_named_company_with_no_device_readings_says_so():
    """The HKEX case: we hold the listing name, the US register does not hold the issuer."""
    out = _text(_archive_block({"entity_name": "歸創通橋", "entity_context": {}}))
    assert "歸創通橋" in out
    assert "不在美国 UDI" in out
    assert "没有器械读数" in out
    assert "这不是「查不到」" in out, (
        "the whole point is to separate 「this register does not cover it」 from 「we could not find it」")


def test_it_does_not_link_to_a_company_page_that_would_deny_the_company():
    """`/company?q=歸創通橋` answers 「没有这家公司」, which is a stronger claim than we can make.

    An issuer that files in Hong Kong is not absent from the world; it is absent from the register we read.
    """
    html = _archive_block({"entity_name": "歸創通橋", "entity_context": {}})
    assert "/company?q=" not in html


def test_no_name_and_no_context_renders_nothing():
    """Nothing is better than a block about nobody: an unnamed row must not invent a subject."""
    assert _archive_block({"entity_context": {}}) == ""
    assert _archive_block({}) == ""


def test_a_matched_company_still_gets_the_full_reading():
    """The new branch must not swallow the case that already worked."""
    out = _text(_archive_block({
        "entity_name": "MEDTRONIC",
        "entity_duns": "006261481",
        "entity_context": {"name": "MEDTRONIC, INC.", "devices": 29841, "codes": 74},
    }))
    assert "DUNS 006261481" in out
    assert "29,841" in out
    assert "不在美国 UDI" not in out, "a matched company is not a miss"
    assert "MEDTRONIC, INC." in out


def test_the_name_is_escaped():
    """A listing name arrives from an exchange feed; it must not be interpolated raw."""
    html = _archive_block({"entity_name": "<script>alert(1)</script>", "entity_context": {}})
    assert "<script>" not in html
    assert "&lt;" in html or "script" not in html
