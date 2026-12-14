"""R27: 研究记录的「证据来源」给库表名一句中文说明（表名保留英文）.

2026-12-14 实测生产：research_report.sections 里的证据表名分布
  k510_lineage 908 · intel_event 902 · spec_counts 697 · pma_approval 421 · fda_document_section 350 ·
  fda_letter_fact 53 · product_name 48 · bulk_patent_assignee 35 · fda_document 21 · paper_device_link 5
表名是审计凭据（要能对上库里的表），所以保留英文原样，旁边加一句中文说明它是干什么的。
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar.research_pages import EVIDENCE_TABLE_ZH, _table_gloss  # noqa: E402


def test_the_ten_tables_seen_in_production_have_a_gloss():
    for table in ("k510_lineage", "intel_event", "spec_counts", "pma_approval",
                  "fda_document_section", "fda_letter_fact", "product_name",
                  "bulk_patent_assignee", "fda_document", "paper_device_link"):
        assert _table_gloss(table), table


def test_an_unknown_table_gets_no_gloss_and_no_invented_name():
    assert _table_gloss("some_new_table") == ""
    assert _table_gloss("") == ""
    assert _table_gloss(None) == ""


def test_the_raw_table_name_is_kept_for_audit():
    assert "k510_lineage" in EVIDENCE_TABLE_ZH
