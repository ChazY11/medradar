"""第 198 轮：日期形状不一致会让「按日期算」的所有东西静默出错。

实测（tc）

    openfda_maude 的 source_published_at 是 `20261006`（FDA 的紧凑日期），
    而所有其它源是 `2026-10-06`。

两个后果，第二个更坏：

1. 「距上次发布多少天」算不出来（第 197 轮显示 64 天，其实是巧合）；
2. **字符串比较 `"20261006" >= "2026-12-02"` 为真**（'1' > '-'），于是那 42 条被算成「近 7 天新增」——
   第 197 轮我报的「openfda_maude 近 7 天 42 条」是**错的**，它实际 65 天没有新数据。

修法：事件构造时统一走 `_iso_date()`；存量 42 行回填；产出率工具自己检查日期形状并报警。
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_maude_publishes_an_iso_date_like_every_other_lane():
    text = (ROOT / "medradar" / "intelligence" / "events" / "regulatory.py").read_text(encoding="utf-8")
    # 事件构造的顺序是：evidence(...) 之后才是 source_published_at，所以要看**之后**那一段
    # （第一版我往回看了 600 字符，断言自然失败——测试自己写错了方向）。
    start = text.index("source_type=\"openfda_maude\"")
    window = text[start:start + 900]
    assert "source_published_at=_iso_date(received)" in window, "maude 的发布时间必须走 _iso_date 归一"
    assert "source_published_at=received," not in window, "不能再把紧凑日期直接写进库"


def test_the_yield_tool_reports_a_non_iso_date_instead_of_computing_on_it():
    text = (ROOT / "tools" / "ops" / "source_yield.py").read_text(encoding="utf-8")
    assert "日期形状" in text, "工具必须自己检查日期形状"
    assert "text.isdigit() and len(text) == 8" in text, "要能认出紧凑日期"
