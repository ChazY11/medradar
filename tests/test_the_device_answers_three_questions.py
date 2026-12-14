"""R13: `/device` 顶上三问三答 —— 获批了吗 / 有安全信号吗 / 有研究吗.

2026-12-14。反馈是「像数据库，不像网站」。上一版是一句「公开记录里：1 条批文；0 条规格；…」——仍是一串数，
读者要自己判断「这回答的是我的哪个问题」。三个问题按读者打开页面的顺序排，口径限定词一个不丢。
"""
from __future__ import annotations

import sys
from types import SimpleNamespace

sys.path.insert(0, ".")
from medradar.radar.pages import _device_one_liner  # noqa: E402


def _call(**overrides):
    head = SimpleNamespace(brand_name="X", company_name="Y", product_codes=["OUR"])
    clearance = SimpleNamespace(decision_date="2026-11-10")
    timeline = SimpleNamespace(clearances={"K1": clearance})
    kwargs = dict(failures=SimpleNamespace(events=0, method=""),
                  trials=SimpleNamespace(trials=0, method=""),
                  papers=SimpleNamespace(papers=0, level=""), patents=None, spec_count=0)
    kwargs.update(overrides)
    return _device_one_liner(head, timeline, **kwargs)


def test_the_three_reader_questions_are_answered_in_order():
    html = _call()
    assert "获批了吗？" in html and "有安全信号吗？" in html and "有研究吗？" in html
    assert html.index("获批了吗？") < html.index("有安全信号吗？") < html.index("有研究吗？")


def test_the_numbers_come_from_the_arguments():
    html = _call(spec_count=4, trials=SimpleNamespace(trials=12, method="sponsor_query"),
                 papers=SimpleNamespace(papers=565, level="company"))
    assert "1</b> 条批文" in html
    assert "最近批准 <b>2026-11-10</b>" in html
    assert "4</b> 条规格" in html
    assert "12</b> 条在研试验" in html and "公司级" in html
    assert "565</b> 篇论文" in html and "公司级" in html


def test_the_qualifier_travels_with_the_number():
    """「3 条失效记录」不带「品牌族匹配」会被读成「这台器械有 3 条」。"""
    html = _call(failures=SimpleNamespace(events=3, method="brand_exact"))
    assert "3</b> 条失效记录" in html
    assert "品牌族匹配" in html


def test_a_zero_does_not_become_a_safety_claim():
    html = _call(failures=SimpleNamespace(events=0, method=""))
    assert "没有匹配到失效记录" in html
    assert "不等于没有不良事件" in html
    assert "0</b> 条失效记录" not in html


def test_no_clearance_means_no_date_is_printed():
    timeline = SimpleNamespace(clearances={})
    head = SimpleNamespace(brand_name="X", company_name="Y", product_codes=[])
    html = _device_one_liner(head, timeline, failures=SimpleNamespace(events=0, method=""),
                             trials=SimpleNamespace(trials=0, method=""),
                             papers=SimpleNamespace(papers=0, level=""), patents=None, spec_count=0)
    assert "最近批准" not in html
    assert "0</b> 条批文" in html
