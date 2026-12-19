"""企业自己的新闻中心是一条独立登记表，但它必须被同一把尺量到。

Round 741。`docs/DATA_STRATEGY.md` 网络 A 的第二类来源（SEC 申报之外的企业主动披露）：2026-12-19 从盒子上
实测四家美国械企的新闻中心都提供 RSS（HTTP 200、能解析出条目），共 25 条，`news_rss.lead_events` 从中读出
7 条线索——其中 `Medtronic completes acquisition of Contego Medical` 正是指令 §1 点名的那种漏报形状。

这一条车道能悄悄失效的方式不是「取不到」，而是**配了地址、没有任何尺子量它**：

    `feed_head_check` / `feed_frontier` / `verification_coverage` 三把尺子都只读 `feeds.all_feeds()`
    ——不并进 `all_feeds()`，这四条 feed 就是「配了地址、从没跑过」，而站点上看起来是覆盖。

所以下面的测试钉的是三件事：登记表被三把尺子看得见；证据标出「这是企业自己说的」；一个源坏了不影响别的源。
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.intelligence.events import company_ir, feeds, news_rss  # noqa: E402
from medradar.intelligence.events.steps import step_for  # noqa: E402
from tools.ops import scan_news_leads  # noqa: E402


def _item(source_id: str, title: str, published: str = "2026-12-14T11:45:00+00:00") -> dict:
    return {"source_id": source_id, "title": title, "link": f"https://example.test/{source_id}/x",
            "published": published, "summary": "Medtronic today announced it completed the acquisition."}


def _fake_fetch(source_id: str, url: str, timeout: float = 45.0) -> list[dict]:
    return [_item(source_id, "Medtronic completes acquisition of Contego Medical")]


# --- 尺子看得见这条车道 ---------------------------------------------------

def test_every_company_ir_feed_has_a_lane_and_a_step():
    """车道决定「怎么量」，步骤决定「账本里谁在报它」。缺一个，这条 feed 就无人测量。"""
    for source_id in company_ir.FEEDS:
        assert feeds.LANE_OF_SOURCE.get(source_id) == "leads", \
            f"{source_id} 没有车道，feed_head_check 用的尺子就没有定义"
        assert step_for(source_id) == "news", \
            f"{source_id} 骑的是 news 这一步，账本里没有它自己的行"


def test_the_company_ir_feeds_are_in_the_one_registry_the_rulers_read():
    """`feed_head_check` / `feed_frontier` / `verification_coverage` 都只读 `all_feeds()`。

    第二轮登记的 feed 不并进这里，就是「配了地址、从没跑过」的静默零条——所以这一条是这批测试里最重要的一条。
    """
    everything = feeds.all_feeds()
    for source_id, url in company_ir.FEEDS.items():
        assert everything.get(source_id) == url, f"{source_id} 不在 all_feeds() 里，三把尺子都量不到它"


def test_a_newsroom_clash_with_the_media_registry_would_be_visible():
    """两个登记表用同一个 `source_id` 会让后写的地址静默覆盖前一个。`ir_` 前缀是有意的。"""
    assert not set(company_ir.FEEDS) & set(news_rss.FEEDS)


def test_the_ir_prefix_is_the_one_place_that_says_who_spoke():
    """`is_company_ir` 是唯一判据：不再另记 `extra["lane"]` 之类的标记键，免得和登记表漂移。"""
    for source_id in company_ir.FEEDS:
        assert company_ir.is_company_ir(source_id)
    for source_id in news_rss.FEEDS:
        assert not company_ir.is_company_ir(source_id)
    assert not company_ir.is_company_ir(None)


# --- 证据标出「这是企业自己说的」 -----------------------------------------

def test_the_evidence_says_the_company_said_it(monkeypatch):
    """同一句标题，走企业车道与走媒体车道，读者必须能分清谁在说话。"""
    monkeypatch.setattr(news_rss, "fetch_feed", _fake_fetch)
    events, failures = company_ir.collect({"ir_medtronic": "https://example.test/feed"})
    assert failures == {}
    assert len(events) == 1

    evidence = events[0].evidence[0]
    assert evidence.source_type == "company_ir"

    # 句子、链接、时间一个都不动：与媒体车道读同一条条目得到的结果必须一致。
    baseline = news_rss.lead_events([_item("ir_medtronic", "Medtronic completes acquisition of Contego Medical")])[0]
    assert evidence.url == baseline.evidence[0].url
    assert evidence.quote == baseline.evidence[0].quote
    assert evidence.published_at == baseline.evidence[0].published_at
    assert events[0].source_published_at == baseline.source_published_at


def test_the_newsroom_headline_is_not_promoted_to_a_fact(monkeypatch):
    """RSS 里只有标题，所以企业自己的稿子也按线索层处理——不改数字，只改来源类别。

    要抬高得先抓正文存成 `quote`。这条测试防的是「是企业自己说的，那就给高点」这种没有证据的加码。
    """
    monkeypatch.setattr(news_rss, "fetch_feed", _fake_fetch)
    events, _ = company_ir.collect({"ir_medtronic": "https://example.test/feed"})
    baseline = news_rss.lead_events([_item("ir_medtronic", "Medtronic completes acquisition of Contego Medical")])[0]
    assert company_ir.CONFIDENCE_CAP <= 0.5
    assert events[0].confidence == baseline.confidence
    assert events[0].confidence <= 0.5


def test_the_event_records_which_newsroom_it_came_from(monkeypatch):
    """账本与延迟统计按 `source_id` 分得开——所以 `extra["feed"]` 必须是 `ir_*`。"""
    monkeypatch.setattr(news_rss, "fetch_feed", _fake_fetch)
    events, _ = company_ir.collect({"ir_medtronic": "https://example.test/feed"})
    assert events[0].extra.get("feed") == "ir_medtronic"
    assert events[0].extra.get("lane") is None, "车道回答的是「怎么量」，不为企业来源另记一个值"


# --- 一个源坏了不影响其他源 -----------------------------------------------

def test_one_unreachable_newsroom_does_not_hide_the_others(monkeypatch):
    def fetch(source_id: str, url: str, timeout: float = 45.0) -> list[dict]:
        if source_id == "ir_abbott":
            raise RuntimeError("ir_abbott: HTTP 403")
        return [_item(source_id, "Medtronic completes acquisition of Contego Medical")]

    monkeypatch.setattr(news_rss, "fetch_feed", fetch)
    events, failures = company_ir.collect({"ir_medtronic": "https://example.test/a",
                                           "ir_abbott": "https://example.test/b"})
    assert set(failures) == {"ir_abbott"}
    assert "HTTP 403" in failures["ir_abbott"]
    assert len(events) == 1 and events[0].extra["feed"] == "ir_medtronic"


# --- 扫描器两条登记表都跑，并且把数字打出来 -------------------------------

def test_the_scanner_reads_both_news_registries(monkeypatch):
    """只跑 `news_rss` 的版本会让企业这一路「配了地址、从没跑过」，而账本里看不出来。"""
    media = news_rss.lead_events([_item("news_medtechdive", "Stryker to acquire Inari Medical")])
    ir = news_rss.lead_events([_item("ir_medtronic", "Medtronic completes acquisition of Contego Medical")])
    for event in ir:
        event.evidence = [replace(event.evidence[0], source_type=company_ir.SOURCE_TYPE)]
    monkeypatch.setattr(news_rss, "collect", lambda feeds=None: (media, {"news_mdo": "HTTP 403"}))
    monkeypatch.setattr(company_ir, "collect", lambda feeds=None: (ir, {"ir_jnj": "HTTP 500"}))

    events, failures = scan_news_leads.collect_all()
    assert len(events) == len(media) + len(ir)
    assert set(failures) == {"news_mdo", "ir_jnj"}, "两条登记表的失败原因都要留下，不能只剩一个"


def test_the_scanner_prints_how_many_came_from_each_registry(monkeypatch):
    """0 条和没跑长一个样，所以数字必须打出来。分法按 `source_id`，不靠另记的标记键。"""
    media = news_rss.lead_events([_item("news_medtechdive", "Stryker to acquire Inari Medical")])
    ir = news_rss.lead_events([_item("ir_medtronic", "Medtronic completes acquisition of Contego Medical")])
    assert scan_news_leads.split_registries(media + ir) == (len(media), len(ir))
    assert scan_news_leads.split_registries([]) == (0, 0)
