"""FLAGSHIP FACTORY-001 verified batch publication surface."""
from __future__ import annotations

from pathlib import Path

try:
    from medradar.radar import flagship_pages as fp
except Exception:  # fastapi may be absent in offline suites
    fp = None


def _skip():
    if fp is None:
        import pytest
        pytest.skip("web dependencies missing; flagship factory surface tests skipped")


def test_factory_verified_index_and_files():
    _skip()
    rows = fp._factory_verified_index()
    assert len(rows) == 15
    root = Path(__file__).resolve().parents[1]
    for row in rows:
        slug = row["slug"]
        pdf = root / "docs" / "flagship-factory" / slug / (slug + "-report.pdf")
        assert pdf.is_file() and pdf.stat().st_size >= 100000, slug
        data = fp._factory_verified(slug)
        assert data and data["status"] == "verified_batch"
        assert data["identity"]["udi_di"]
        assert data["sources"] and data["pdf"]["sha256"]


def test_factory_verified_page_is_separate_and_real():
    _skip()
    slug = "omnifit-20-series-i-insert-k261624"
    page = fp.factory_verified_html(slug)
    assert page is not None
    for needle in ("批次核验档案（代理核验）", "FLAGSHIP FACTORY-001", "K261624", "scope=\"col\"", "aria-labelledby=\"fv-params\"", "lang=\"en\"", "<time datetime=", "fv-table-wrap", "Howmedica Osteonics", "07613327022827",
                   "https://www.accessdata.fda.gov/", f"/flagship/{slug}/report.pdf", "核验版报告 PDF", "阅读边界", "产品族 / 领域", "关节假体与骨修复材料", "同产品族批次档案", "/flagship/mobilelink-acetabular-cup-40mm-id-k261009", "多孔非骨水泥型金属/高分子髋关节假体", "加速老化验证货架期", "p.10"):
        assert needle in page, needle
    assert "fetched 2026" not in page and "HTTP 200" not in page
    assert "/flagship/millipede88-access-catheter-k253901" in fp.index_html()
    assert "/flagship/northstar-mapping-map01-or-map01-k261119" in fp.index_html()
    assert "/flagship/uangio-aviva-cx-k253726" in fp.index_html()
    assert "/flagship/septalign-spln001-k260620" in fp.index_html()
    assert "/flagship/access-nt-probnp-k262109" in fp.index_html()
    assert fp._factory_verified("not-a-real-slug") is None
    assert fp.factory_verified_html("not-a-real-slug") is None


def test_factory_section_is_on_flagship_index_alongside_ten_flagships():
    _skip()
    html = fp.index_html()
    assert 'id="factory-verified"' in html
    # 2026-12-23: the index is paginated at 24 cards per page and no longer needs content-visibility skipping
    assert 'fp-index-grid' in html and 'fp-card-visual' in html
    paged = fp.index_html('', '', 1)
    assert 'fp-pager' in paged or 'aria-label="旗舰档案分页"' in paged
    assert 'scroll-margin-top:84px' in html
    assert "批次核验档案（代理核验 · 15 款）" in html
    assert "/flagship/omnifit-20-series-i-insert-k261624" in html
    assert "/flagship/intellivue-mx850" in html
    assert "/flagship/farawave-31mm" in html
