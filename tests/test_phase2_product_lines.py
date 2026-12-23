"""PHASE II: Chinese R&D product-line navigation (/directory → /line → verified FDA codes)."""
from __future__ import annotations

from medradar.radar import product_lines as pl


def test_ten_priority_lines_are_defined_with_verified_codes():
    assert len(pl.PRODUCT_LINES) == 10
    ids = [x["id"] for x in pl.PRODUCT_LINES]
    assert len(ids) == len(set(ids))
    for line in pl.PRODUCT_LINES:
        assert line["zh"] and line["codes"], line
        assert all(isinstance(c, str) and len(c) == 3 for c in line["codes"]), line
    names = {x["zh"] for x in pl.PRODUCT_LINES}
    assert {"外科设备与耗材", "患者监护", "呼吸与麻醉", "急救与生命支持", "新生儿", "心电",
            "手术室设备", "超声与影像", "心血管介入", "体外诊断"} <= names


def test_exact_line_names_route_and_substrings_do_not():
    assert pl.match_line("患者监护")["id"] == "patient_monitoring"
    assert pl.match_line(" 呼吸与麻醉 ")["id"] == "respiratory_anesthesia"
    assert pl.match_line("心血管介入")["id"] == "cardiovascular_intervention"
    assert pl.match_line("患者监护仪")["id"] == "patient_monitoring"
    assert pl.match_line("不存在的产品线") is None
    assert pl.match_line("手术室设备的清理") is None  # only whole names match, never a phrase


def test_directory_and_line_render_real_links():
    from medradar.radar.showcase_pages import directory_body
    directory = directory_body()
    assert "/line?id=patient_monitoring" in directory
    assert "按产品线浏览" in directory
    assert "按其他维度浏览" in directory and 'href="/areas"' in directory and '监管路径：PMA' in directory
    assert 'href="/search?q=%E7%A7%91%E6%9B%BC"' in directory  # 科曼 browsable from /directory
    for line in pl.PRODUCT_LINES:
        body = pl.line_page_html(line)
        assert line["zh"] in body
        assert "/code?code=" + line["codes"][0] in body
        assert "/search?q=" in body


def test_search_redirects_line_names_before_scholar(tmp_path, monkeypatch):
    import sqlite3
    from fastapi.testclient import TestClient
    from medradar.radar.api import RadarService
    from medradar.radar.pages import pages_router
    db = tmp_path / "reference_slim.db"
    con = sqlite3.connect(db)
    con.executescript("CREATE TABLE udi_company (company_name TEXT, device_count INTEGER, labeler_duns TEXT); CREATE TABLE udi_device (di TEXT, brand_name TEXT, company_name TEXT, version_or_model TEXT, labeler_duns TEXT);")
    con.commit(); con.close()
    monkeypatch.setenv("MEDRADAR_REFERENCE_DB", str(db))
    client = TestClient(pages_router(RadarService(str(tmp_path))), follow_redirects=False)
    for name, lid in [("患者监护", "patient_monitoring"), ("心血管介入", "cardiovascular_intervention"), ("体外诊断", "ivd")]:
        r = client.get("/search", params={"q": name})
        assert r.status_code == 303 and r.headers["location"] == "/line?id=" + lid, (name, r.headers.get("location"))
    r = client.get("/line", params={"id": "patient_monitoring"})
    assert r.status_code == 200 and "MHX" in r.text and "/code?code=MHX" in r.text
    assert client.get("/line", params={"id": "nope"}, follow_redirects=False).status_code == 303


def test_fleet_batch_is_marked_as_l1_automatic_draft_not_expert_reviewed():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "medradar" / "radar" / "flagship_pages.py").read_text(encoding="utf-8")
    assert "L1 · 自动核验草稿（未人工复核）" in src
    assert "if fid in _FLEET_IDS:" in src and "tag += '<span class=\"fp-tag\">L1" in src


def test_fleet_index_and_detail_use_approved_media_images():
    """Founder 2026-12-23: fleet cards stayed on the SVG placeholder although their media-index had an
    approved official image. The index card and the fleet detail hero must both consult _fleet_media_visual."""
    from medradar.radar import flagship_pages as F
    html = F.index_html()
    assert "/flagship/assets/media/" in html, "index cards never show fleet media"
    approved = []
    for row in F._FLEET_ROWS:
        slug = str(row.get("slug") or "")
        vis = F._fleet_media_visual(slug)
        if vis:
            approved.append((slug, vis))
    assert approved, "fixture should hold at least one approved fleet media image"
    slug, vis = approved[0]
    assert "/flagship/assets/media/" + slug + "/" in vis
    assert ('/flagship/assets/media/' + slug + '/') in html
    # a no_official_image row keeps the honest placeholder cover (no invented image)
    for row in F._FLEET_ROWS:
        s2 = str(row.get("slug") or "")
        if not F._fleet_media_visual(s2):
            assert F._card_visual(str(row.get("file")), s2, "x").find("/flagship/assets/cover/") >= 0
            break
