"""An indexed association is not a claim. (PRODUCT-QA #574, P0)

Measured on production, 2026-12-12 (round 321):

    SELECT source, COUNT(*), SUM(evidence IS NULL OR TRIM(evidence)='') FROM k510_lineage GROUP BY source
      corpus510k    3,967    evidence-less: 0
      nightly_json 50,551    evidence-less: 50,551      ← section_name = 'nightly'

The device page printed both as 「声称前代」. The independent acceptance report #574 named three cases:
`K213799` listed six "claimed predecessors", the first being `K043103` — which the PDF mentions in an
interface context, while §6 names `K202405` as the predicate. `K263827` and `K251702` show the mirror
failure (the page said "nothing extractable" while the PDF names one).

The 50,551 rows come from `lineage.import_json()`: openFDA's index, no section, no sentence. Nothing
about them can be checked by a reader, so they must not be presented as something the applicant said.

This test pins the separation and the ordering that makes the evidence-backed edge the first one shown.
"""

from __future__ import annotations

import sqlite3
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar import lineage  # noqa: E402


def _db(rows: list[tuple[str, str, str, str | None, str]]) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.executescript(lineage.SCHEMA)
    for subject, predicate, section, evidence, source in rows:
        con.execute(
            "INSERT INTO k510_lineage(subject_k, predicate_k, section_name, evidence, extracted_at, source)"
            " VALUES(?,?,?,?,?,?)", (subject, predicate, section, evidence, "2026-12-12", source))
    return con


def test_predecessors_carry_their_source():
    con = _db([("K213799", "K202405", "predicate_device", "…equivalent to K202405.", "corpus510k")])
    rows = lineage.predecessors(con, "K213799")
    assert rows and rows[0]["source"] == "corpus510k"


def test_the_evidence_backed_edge_is_listed_first():
    """The page shows the first four; an unordered list put the indexed one first and it was wrong."""
    con = _db([
        ("K213799", "K043103", "nightly", None, "nightly_json"),
        ("K213799", "K202405", "predicate_device", "…equivalent to K202405.", "corpus510k"),
    ])
    rows = lineage.predecessors(con, "K213799")
    assert [r["predicate_k"] for r in rows][0] == "K202405"


def test_an_indexed_row_has_no_evidence_to_show():
    con = _db([("K213799", "K043103", "nightly", None, "nightly_json")])
    rows = lineage.predecessors(con, "K213799")
    assert rows[0]["section_name"] == "nightly"
    assert not (rows[0]["evidence"] or "").strip()


def test_the_page_separates_the_two_sources():
    """文案层：正文点名与索引关联必须分开说，且索引那句要写明「未在正文中逐字确认」。"""
    text = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert "claimed = [row for row in parents" in text
    assert "indexed = [row for row in parents" in text
    assert "未在正文中逐字确认" in text
    assert "我们不把它们当作" in text


def test_both_summary_sites_count_only_the_claimed_edges():
    """页面顶部那句「声称前代 6 个（K043103 等）」来自 `_ledger_lineage_state`，
    不是下方对比块——第一版只修了对比块，生产页面照旧。两处都必须按来源分开。"""
    text = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert text.count('claimed = [r for r in parents if str(r.get("source") or "") == "corpus510k"]') >= 2
    assert '正文没有点名前代；索引里有' in text
    # 旧的、把所有来源都算成声称的写法必须消失
    assert '声称前代 {len(parents)} 个（' not in text
