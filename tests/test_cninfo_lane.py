"""第 174 轮：A 网络里第一条中国来源（巨潮）。

A 网络此前只有 `sec_edgar`（美国）与 `hkex_news`（香港）。**中国 A 股的器械公司完全看不见**——
而中国是全球第二大器械市场，510(k) 里频繁出现的安徽、杭州、苏州厂商，在本国公告了什么，我们一无所知。

实测 2026-12-09（`tc`）：

    POST http://www.cninfo.com.cn/new/hisAnnouncement/query
    全站 9 天窗口 12,057 条公告；searchkey=医疗器械 2.5 个月 391 条
    60 天窗口入库 31 条器械公告 · live 5 · 台账 OPERATIONAL 31 观测 · 31 事件
    真实样本：688410 山外山取得医疗器械变更注册文件 · 300869 康泰医学注册证变更
             688298 东方生物获得医疗器械注册证 · 688289 圣湘生物 · 688656 浩欧博

两条必须守住的规矩
------------------
1. **`searchkey` 是全站全文检索，不是行业过滤**：`searchkey=医疗器械` 会带回「云南神农农业产业集团」这类
   只是标题里出现该词的农业公司。所以标题里必须真的出现器械词才收。
2. **公告时间是交易所披露时间**（epoch 毫秒），是真实发布时间，所以这条车道能算延迟。
"""

from pathlib import Path

import pytest


def test_a_non_device_announcement_is_rejected():
    from medradar.intelligence.events.cninfo import is_device_announcement

    assert is_device_announcement("关于公司医疗器械注册证变更的公告") is True
    assert is_device_announcement("关于自愿披露全资子公司取得医疗器械变更注册（备案）文件的公告") is True
    # 实测里真的出现过：农业公司只是集团名里带「医疗器械」相关的字，标题里没有器械词
    assert is_device_announcement("2026年11月养殖业务主要经营数据公告") is False
    assert is_device_announcement("关于对外投资设立子公司的公告") is False


def test_the_event_type_comes_from_a_visible_word_list():
    from medradar.intelligence.events.cninfo import classify

    assert classify("关于公司医疗器械注册证变更的公告") == "regulatory_approval"
    assert classify("关于手术机器人获批上市的公告") == "product_launch"
    assert classify("关于签订战略合作协议的公告") == "corporate_change"


def test_the_highlighter_tags_are_stripped():
    from medradar.intelligence.events.cninfo import _clean_title

    assert _clean_title("取得<em>医疗器械</em>注册证") == "取得医疗器械注册证"


def test_the_lane_is_registered_and_scheduled():
    root = Path(__file__).resolve().parents[1]
    registry = (root / "tools" / "ops" / "source_registry.py").read_text(encoding="utf-8")
    script = (root / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")

    assert '"cninfo_announcements"' in registry, "要进台账"
    assert '"A 商业与战略": ["sec_edgar", "hkex_news", "cninfo_announcements"]' in registry, \
        "A 网络要包含这条中国来源"
    assert "scan_cninfo.py" in script, "要接进两小时扫描链"
