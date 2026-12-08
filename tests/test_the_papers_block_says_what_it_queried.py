r"""A field's name is not what its query returns, and the page has to say so.

Round 530 closes the display half of K-63. Measured 2026-12-09 on the live front page: of the eight newest under
「最近发表」, **six had nothing to do with devices** —

    Cultivating rumen methanogens to understand and reduce methane emissions   Microbiology
    Fuelling the calcium pumps in pancreatic diseases                          Clinical Toxicology
    Development of a locus-specific SBDS sequencing assay                      Medical Genetics
    From Acinetobacter genus to Enterobacterales                              Medical Genetics

**Checked, the field list is right.** All twenty specialties in `paper_field` are the twenty device queries in
`QUERIES`, and Microbiology is 「culture medium OR microbial identification device」 — a literal PubMed search that also
matches a paper merely mentioning culture medium. A term-based filter was measured and rejected (16.79 s on 1.8M rows,
still returned the methane paper) and a specialty filter was written, tested and reverted as a no-op.

**Tightening a query changes what the lane collects**, which is a sourcing decision. What the page owes a reader
meanwhile is the honest sentence it now carries: these are literal search terms, so an IVD / 检验医学 field returns work
about the technique as well as work about an instrument.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import pages  # noqa: E402

SOURCE = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")


def _block() -> str:
    return pages.landing(
        stats={"设备注册": 100}, examples=[("K1", "按 K 号")],
        data={"recent_papers": [{"paper_id": "P1", "title": "Cultivating rumen methanogens",
                                 "published_at": "2026-12-02", "specialty": "Microbiology"}],
              "fields_with_papers": 5, "fields_total": 20, "recent_total": 5,
              "recent_days": 14, "recent_until": "2026-12-09"})


def test_the_block_says_the_queries_are_literal():
    html = _block()
    assert "器械相关检索词" in html
    assert "只提到方法" in html


def test_it_names_the_fields_where_that_happens():
    """A reader should not have to guess which of the twenty behaves this way."""
    html = _block()
    for field in ("微生物", "临床化学", "血液学", "病理", "毒理", "遗传"):
        assert field in html, field


def test_the_examples_are_the_queries_themselves():
    """「培养基」「鉴定仪」「测序试剂」 are the literal terms in QUERIES, not a paraphrase."""
    html = _block()
    for term in ("培养基", "鉴定仪", "测序试剂"):
        assert term in html, term


def test_the_old_honest_sentence_survives():
    """The block already said 「不是全部新论文」; that must not be replaced by the new sentence."""
    html = _block()
    assert "不是全部新论文" in html
    assert "期刊预填记录已排除" in html
