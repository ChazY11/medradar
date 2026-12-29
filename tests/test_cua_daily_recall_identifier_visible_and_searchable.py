"""CUA-011 (2026-12-29): public daily recall cards and local search must expose the recall number."""
from __future__ import annotations
import json
from medradar.radar import daily, my_radar as mr

ITEM = {"event_id": "eav-test", "kind": "regulatory", "title": "FDA 召回：Mindray DS USA — BeneVision CMS/DMS", "summary": "迈瑞中央监护网络抖动召回", "company": "Mindray DS USA, Inc.", "importance": 4, "published_raw": "2026-12-22", "url": "https://example.test/recall", "identifier": "recall:Z-0739-2027", "sources": []}

def test_daily_card_shows_official_recall_number_next_to_title():
    html = daily._item(ITEM, "2026-12-29")
    assert "<h3>FDA 召回：Mindray DS USA — BeneVision CMS/DMS</h3>" in html
    assert ('<span class="daily-id" title="官方编号 recall:Z-0739-2027">'
            '编号 Z-0739-2027</span>') in html

def test_internal_composite_identifiers_are_not_printed_as_recall_numbers():
    maude = dict(ITEM, identifier="maude:COMPANY:PRODUCT")
    assert "daily-id" not in daily._item(maude, "2026-12-29")
    hkex = dict(ITEM, identifier="hkex:公告标题")
    assert "daily-id" not in daily._item(hkex, "2026-12-29")

def test_payload_search_text_includes_recall_identifier():
    payload = mr.build_payload(date="2026-12-29", shown=[ITEM], day_total=1, visible_total=1, only="", dates=["2026-12-29"])
    item = payload["items"][0]
    assert item["identifier"] == "recall:Z-0739-2027"
    assert "z-0739-2027" in item["search_text"]
    assert "z-0739-2027" not in mr._norm(item["title"] + " " + item["summary"]), "regression must not rely on title/summary"

def test_history_search_text_and_identifier_are_preserved(tmp_path):
    raw = {"items": [ITEM]}
    (tmp_path / "2026-12-29.json").write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    hist = mr.build_history_payload(days=7, end="2026-12-29", root=tmp_path)
    item = hist["items"][0]
    assert item["identifier"] == "recall:Z-0739-2027"
    assert "z-0739-2027" in item["search_text"]
