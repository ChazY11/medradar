"""Paper detail pages link to the original paper in one click, without invented URLs."""
from __future__ import annotations

from medradar.radar.pages import paper_page


def _page(paper_id: str) -> str:
    return paper_page(record={"title": "Sample paper", "year": "2026-01-01"}, terms=[{"term": "arum", "hits": 3}],
                      brands=[], paper_id=paper_id)


def test_paper_detail_links_to_pmc_pubmed_doi_and_cleans_abstract_level():
    pmc = _page("PMC13713206")
    assert 'href="https://pmc.ncbi.nlm.nih.gov/articles/PMC13713206/"' in pmc
    assert "查看论文原文（PMC） ↗" in pmc
    assert 'target="_blank"' in pmc and 'rel="noopener noreferrer"' in pmc
    assert "abstract_level" not in pmc
    assert "索引里的全文条目" in pmc
    pmid = _page("12345678")
    assert 'href="https://pubmed.ncbi.nlm.nih.gov/12345678/"' in pmid and "查看 PubMed 原文 ↗" in pmid
    doi = _page("10.1000/abc.123")
    assert 'href="https://doi.org/10.1000/abc.123"' in doi and "查看 DOI 原文 ↗" in doi


def test_paper_detail_does_not_invent_link_for_unrecognised_identifier():
    other = _page("biorxiv_10.1101_2024")
    assert "pmc.ncbi.nlm.nih.gov" not in other
    assert "pubmed.ncbi.nlm.nih.gov" not in other
    assert "doi.org/10." not in other
