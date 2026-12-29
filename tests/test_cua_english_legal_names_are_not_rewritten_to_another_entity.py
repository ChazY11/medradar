"""CUA-003 regression (2026-12-29): English legal names are not Chinese aliases.

Real browser: `/company?q=Mindray%20DS%20USA` rendered Shenzhen Mindray's
numbers and called the English input a Chinese name.  The cause was a
contained English brand match (Mindray inside Mindray DS USA) being allowed
to rewrite the query.  The regression keeps pinyin/Chinese recovery while
requiring a distinct English legal name to stay verbatim.
"""
from __future__ import annotations

import sqlite3

from medradar.radar import aliases, entity_registry, pages


def _client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from medradar.radar.api import RadarService
    from medradar.radar.pages import pages_router

    db = tmp_path / "reference_slim.db"
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE udi_company (company_name TEXT, device_count INTEGER, labeler_duns TEXT);
        CREATE TABLE udi_device (di TEXT, brand_name TEXT, company_name TEXT, version_or_model TEXT, labeler_duns TEXT);
    """)
    con.execute("INSERT INTO udi_company VALUES ('Shenzhen Mindray Bio-Medical Electronics Co., Ltd.', 1506, '654671304')")
    con.execute("INSERT INTO udi_company VALUES ('Nanjing Mindray Bio-Medical Electronics Co.,Ltd', 97, '111')")
    con.commit()
    con.close()
    monkeypatch.setenv("MEDRADAR_REFERENCE_DB", str(db))
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path / "radar"))
    return TestClient(pages_router(RadarService(str(tmp_path))), follow_redirects=False)


def test_english_legal_name_is_not_rewritten_or_called_chinese():
    hit = aliases.lookup("Mindray DS USA")[0]
    assert hit["search_as"] == "Mindray"
    assert hit["matched_by"] == "英文名包含匹配"
    assert not pages._alias_rewrite_allowed("Mindray DS USA", hit["matched_by"])
    assert not pages._alias_rewrite_allowed("Mindray DS USA", hit["matched_by"], allow_exact_english=True)


def test_real_aliases_still_route_and_pinyin_is_not_called_chinese():
    assert pages._alias_rewrite_allowed("美敦力", "中文名精确匹配")
    assert pages._alias_rewrite_allowed("mairui", "拼音匹配")
    assert pages._alias_rewrite_allowed("Comen", "英文名精确匹配", allow_exact_english=True)
    pinyin_note = pages._alias_note("mairui", "Mindray")
    assert "你输入的是中文名" not in pinyin_note
    assert "英文别名或拼音近似" in pinyin_note
    assert "你输入的是中文名" in pages._alias_note("美敦力", "Medtronic")


def test_company_page_keeps_the_english_legal_name_and_does_not_show_the_parent(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.get("/company", params={"q": "Mindray DS USA"})
    assert response.status_code == 200
    assert "没有找到「Mindray DS USA」" in response.text
    assert "你输入的是中文名" not in response.text
    assert "1,506" not in response.text


def test_unified_search_sends_contained_english_match_to_raw_company_query(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.get("/search", params={"q": "Mindray DS USA"})
    assert response.status_code == 303
    assert response.headers["location"] == "/company?q=Mindray%20DS%20USA"
    assert "company?q=Mindray&" not in response.headers["location"]
