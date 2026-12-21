"""Tests for the unified flagship evidence reader (no DB/network; reads committed flagship JSON)."""
from __future__ import annotations

import json
from pathlib import Path

from medradar.radar import flagship_evidence as fe

ROOT = Path(__file__).resolve().parents[1]


def _res(query, **kw):
    return fe.resolve_flagship(query, explicit_dir=ROOT / "docs" / "data" / "flagship", **kw)


REQUIRED = {"source_id", "source_url", "page_or_section", "subject_id", "match_method", "evidence_grade", "verification_status", "scope", "observed_at"}


def test_founder_farawave_queries_resolve_to_target_31mm():
    for query, method in [("00191506043148", "udi_di"), ("M004PF41M401", "ref"), ("FARAWAVE", "alias_exact"),
                          ("FARAWAVE 31 mm", "alias_exact"), ("FARAWAVE 1.0", "alias_exact"),
                          ("Boston Scientific FARAWAVE", "alias_exact"), ("波士顿科学 脉冲电场消融导管", "alias_exact")]:
        res = _res(query)
        assert res["status"] == "resolved", query
        assert res["slug"] == "FARAWAVE-01"
        assert res["identity"]["ref"] == "M004PF41M401"
        assert res["identity"]["udi_di"] == "00191506043148"
        assert res["matched_by"] == method
    pma = _res("P230030")
    assert pma["status"] == "resolved" and pma["matched_by"] == "pma_system_anchor"
    assert any("系统/家族级" in note or "不应当表述" in note for note in pma["scope_notes"])


def test_nav_and_35mm_never_silently_resolve_to_target():
    for query in ("FARAWAVE NAV", "FARAWAVE 35mm", "FARAWAVE 35 mm"):
        res = _res(query)
        assert res["status"] == "variant_excluded"
        assert any("nav" in x.get("reason", "").lower() or "35" in x.get("reason", "") for x in res["excluded"])
        assert "sections" not in res


def test_evidence_provenance_scopes_and_html():
    res = _res("00191506043148")
    sections = res["sections"]
    assert len(sections["specifications"]) >= 15
    for sp in sections["specifications"]:
        assert REQUIRED <= set(sp)
        assert sp["subject_id"].startswith("FARAWAVE-01:spec:")
    maude = {m["scope"]: m for m in sections["maude"]}
    assert maude["udi_exact_target"]["count"] == 21
    assert maude["brand_broad_not_device_specific"]["count"] == 5665
    assert maude["brand_string_31mm_catheter_not_udi_specific"]["count"] == 862
    assert sections["recalls"][0]["number"] == "Z-2278-2025"
    assert sections["clinical_trials"][0]["nct"] == "NCT04612244"
    assert all(r["scope"] != "variant_exact" or r["number"] == "Z-2278-2025" for r in sections["recalls"])
    html = fe.render_flagship_html(res)
    for needle in ("旗舰深度研究证据", "M004PF41M401", "15", "P230030", "Z-2278-2025", "862", "21", "5665", "NCT04612244"):
        assert needle in html
    summary = fe.render_flagship_summary(res)
    assert "旗舰深度研究证据" in summary and "不是故障率" in summary


def test_k510_anchor_resolution_and_products():
    products = fe.list_products(explicit_dir=ROOT / "docs" / "data" / "flagship")
    assert len(products) >= 10
    res = _res("K233692")
    assert res["status"] == "resolved" and res["slug"].startswith("05-")


def test_resolve_for_payload_uses_identifier_fields():
    payload = {"device": {"identifiers": [{"value": "00191506043148"}]}, "name": "FARAWAVE"}
    res = fe.resolve_for_payload(payload, explicit_dir=ROOT / "docs" / "data" / "flagship")
    assert res and res["status"] == "resolved" and res["slug"] == "FARAWAVE-01"
    assert json.loads(json.dumps(res))["product_id"] == "FLAGSHIP-001-01"


def test_research_package_and_media_index_are_merged():
    res = _res("00191506043148")
    sections = res["sections"]
    rp = sections.get("research_package")
    assert rp and rp.get("schema") == "flagship-002.research-package.v1"
    docs = rp["fda_documents"]
    assert docs and any(d.get("page_or_section") for d in docs)
    assert any(d.get("source_id") == "P230030B" and d.get("source_url") for d in docs)
    bench = rp["engineering_verification"]
    assert bench and any(str(b.get("page_or_section") or "").startswith("p.") for b in bench)
    assert rp["rd_questions"] and rp["rd_questions"][0].get("question")
    mi = sections.get("media_index")
    assert mi and mi.get("asset_count") == 12
    html = fe.render_flagship_html(res)
    for needle in ("结构化技术档案", "研发问题", "工程验证", "媒体资产索引", "P230030B"):
        assert needle in html


def test_product_audit_covers_ten_products():
    rows = fe.audit_flagship(explicit_dir=ROOT / "docs" / "data" / "flagship")
    assert len(rows) == 10
    by = {r["slug"]: r for r in rows}
    fw = by["FARAWAVE-01"]
    assert fw["identity_resolved"] and fw["resolution_method"] == "udi_di"
    assert fw["has_research_package"] and fw["has_media_index"] and fw["media_assets"] == 12
    assert "specifications" in fw["frontend_readable_sections"] and "research_package" in fw["frontend_readable_sections"]
    assert fw["traceable_fda_documents"] >= 6
    assert all("identity_resolved" in r for r in rows)


def test_portfolio_vs_dossier_conflict():
    res = _res("00191506043148")
    conflicts = res.get("data_conflicts") or []
    maude = [c for c in conflicts if c.get("topic") == "maude"]
    if maude:
        assert maude[0]["portfolio_value"] != maude[0]["dossier_value"]
        assert "dossier" in maude[0]["resolution"]
        assert maude[0]["authoritative_source_file"] == "FARAWAVE-01.json"
        assert "组合索引 vs 专项档案对账" in fe.render_flagship_html(res)
        assert any("口径冲突" in n for n in res.get("scope_notes") or [])
    rows = {r["slug"]: r for r in fe.audit_flagship(explicit_dir=ROOT / "docs" / "data" / "flagship")}
    assert "portfolio_conflicts" in rows["FARAWAVE-01"]


def test_audit_api_links_are_canonical_and_encoded():
    rows = fe.audit_flagship(explicit_dir=ROOT / "docs" / "data" / "flagship")
    for r in rows:
        api = r["api"]
        assert api["resolve"].startswith("/api/radar/flagship?query=")
        assert api["detail"].startswith("/api/radar/device?query=")
        assert " " not in api["resolve"] and " " not in api["detail"]
        assert api["page"] in ("/flagship", "/flagship/farawave-31mm")
    masimo = next(r for r in rows if r["slug"] == "10-MASIMO-ROOT")
    assert "%20" in masimo["api"]["resolve"] or "%2F" in masimo["api"]["resolve"]


def test_audit_includes_portfolio_and_image_registry():
    rows = fe.audit_flagship(explicit_dir=ROOT / "docs" / "data" / "flagship")
    assert len(rows) == 10
    fw = next(r for r in rows if r["slug"] == "FARAWAVE-01")
    assert fw["portfolio_index"]["priority_tier"] == "reference"
    assert fw["portfolio_index"]["publication_exists_zh"] is True
    assert fw["portfolio_index"]["metrics"]["rd_questions"] == 4
    assert fw["official_images"]["status"] == "in_use_official"
    assert fw["official_images"]["asset_count"] >= 1
    assert all("portfolio_index" in r and "official_images" in r for r in rows)


def test_products_index_is_frontend_ready():
    rows = fe.list_products(explicit_dir=ROOT / "docs" / "data" / "flagship")
    assert len(rows) == 10
    assert all(r["has_research_package"] and r["has_media_index"] and r["media_assets"] > 0 for r in rows)
    fw = next(r for r in rows if r["slug"] == "FARAWAVE-01")
    assert fw["specs_count"] == 15 and fw["sources"] == 29 and fw["research_package"]["rd_questions"] == 4


def test_payload_etag_and_cache_headers():
    a = {"b": 2, "a": 1}
    b = {"a": 1, "b": 2}
    c = {"a": 1, "b": 3}
    assert fe.payload_etag(a) == fe.payload_etag(b)
    assert fe.payload_etag(a) != fe.payload_etag(c)
    h = fe.cache_headers(a)
    assert h["ETag"].startswith('W/"') and h["Cache-Control"] == "public, max-age=60"
    assert fe.cache_headers(c)["ETag"] != h["ETag"]


def test_device_public_labels_are_chinese_and_hide_internal_codes():
    from medradar.radar.pages import gap_note

    res = _res("MX850")
    html = fe.render_flagship_html(res) + fe.render_flagship_summary(res)
    for token in ("FLAGSHIP", "ROLE01", "research-package", "key_parameters", "device_page_ref",
                  "reported_query_scope", "bench_nonclinical", "vendor", "supported"):
        assert token not in html, token
    assert "旗舰深度研究证据" in html
    assert "关联方式：" in html
    assert fe._matched_by_zh("device_page_ref") == "产品页精确匹配"
    assert "统计口径：已报告查询口径" in html
    assert "统计口径：台架 / 非临床验证" in html
    gap = gap_note("trial_sponsor_not_searched", where="Zimmer Biomet")
    assert "<code>" not in gap
    assert 'data-gap-code="trial_sponsor_not_searched"' in gap
    assert 'href="/trials?q=Zimmer%20Biomet"' in gap
