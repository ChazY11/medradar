"""PROMETHEUS Round 35: every evidence table used by research records has a Chinese gloss."""
from __future__ import annotations

from medradar.radar.research_pages import EVIDENCE_TABLE_ZH, _gloss_tables, _table_gloss


def test_evidence_tables_used_in_production_have_glosses():
    for table in ("intel_event", "fda_document_section", "k510_lineage", "spec_counts",
                  "maude_failure_index", "paper_device_link", "corpus510k", "pma_approval",
                  "bulk_patent_assignee", "fda_letter_fact", "product_name", "fda_document",
                  "pdf_link_check"):
        assert _table_gloss(table), table
    assert "归档 510(k) 摘要语料" in _gloss_tables("来源见 corpus510k")
    assert "MAUDE 失效/不良事件索引" in _gloss_tables("maude_failure_index 显示 0 行")
    assert len(EVIDENCE_TABLE_ZH) >= 13
