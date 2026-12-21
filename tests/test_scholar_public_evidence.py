"""Scholar result pages expose one-click original paper links and Chinese public labels."""
from __future__ import annotations

try:
    from medradar.radar import scholar_pages as sp
except Exception:  # fastapi is optional in offline suites
    sp = None


def _skip_if_no_fastapi():
    if sp is None:
        import pytest
        pytest.skip("fastapi not installed; Scholar HTML helper test skipped")


def test_scholar_primary_link_for_pmc_pmid_doi_and_none():
    _skip_if_no_fastapi()
    pmc = sp._sch_primary_link({"pmcid": "PMC13741229", "pmid": "42997225"})
    assert 'href="https://pmc.ncbi.nlm.nih.gov/articles/PMC13741229/"' in pmc
    assert "查看论文原文（PMC） ↗" in pmc
    assert 'target="_blank"' in pmc and 'rel="noopener noreferrer"' in pmc
    pmid = sp._sch_primary_link({"pmid": "42997225"})
    assert 'href="https://pubmed.ncbi.nlm.nih.gov/42997225/"' in pmid and "查看 PubMed 原文 ↗" in pmid
    doi = sp._sch_primary_link({"doi": "10.1093/ehjcr/ytag813"})
    assert 'href="https://doi.org/10.1093/ehjcr/ytag813"' in doi and "查看 DOI 原文 ↗" in doi
    assert sp._sch_primary_link({"title": "no identifiers"}) == ""


def test_scholar_public_labels_are_chinese():
    _skip_if_no_fastapi()
    assert sp._sch_scope_label("local") == "本地索引"
    assert sp._sch_scope_label("external") == "公开外部来源"
    assert sp._sch_sort_label("relevance") == "相关性"
    assert sp._sch_status_label("ok") == "正常"
    assert sp._sch_source_label("pubmed") == "PubMed"
    reason = sp._sch_reason_zh("abstract matched: FARAWAVE；fulltext matched: PFA；linked product/company metadata present")
    assert "摘要匹配：FARAWAVE" in reason and "全文匹配：PFA" in reason
    assert "已关联产品 / 公司信息" in reason and "abstract matched" not in reason
    assert sp._sch_reason_zh("pubmed_elink:pubmed_pubmed:neighbor_score") == "PubMed 主题 / 引用相似推荐"
    assert sp._sch_status_label("partial") == "部分可用"


def test_scholar_relations_page_uses_title_and_chinese_labels(monkeypatch):
    _skip_if_no_fastapi()
    import sys
    import types
    from medradar.radar import scholar_pages as sp

    payload = {
        "paper": {"title": "测试论文标题", "pmcid": "PMC123456", "pmid": "12345678"},
        "overall_status": "ok", "products": [], "companies": [],
        "citations": {"status": "ok", "total": 0, "results": []},
        "references": {"status": "ok", "total": 1, "results": [
            {"title": "Ref paper", "url": "https://example.org/ref", "journal": "J", "published_at": "2024", "authors": "A"}]},
        "patents": {"status": "ok", "total": 0, "results": []},
        "trials": {"status": "ok", "total": 0, "results": []},
    }
    fake = types.ModuleType("medradar.radar.scholar_relations")
    fake.relations = lambda *a, **k: payload
    monkeypatch.setitem(sys.modules, "medradar.radar.scholar_relations", fake)
    monkeypatch.setattr(sp, "layout", lambda *, title, body, active="": body)
    rendered = sp.scholar_relations_page(id="PMC123456", limit=20).body.decode("utf-8")
    assert "论文关系：测试论文标题" in rendered
    assert "总体状态：正常" in rendered and "总体状态：ok" not in rendered
    assert "引用关系" in rendered and "参考文献关系" in rendered
    assert "citations" not in rendered and "references" not in rendered
    assert 'href="https://pmc.ncbi.nlm.nih.gov/articles/PMC123456/"' in rendered
    assert 'href="https://example.org/ref"' in rendered and 'rel="noopener noreferrer"' in rendered
