"""The active-research reader separates facts, original evidence, unknowns and internal provenance."""
from __future__ import annotations

import re
import shutil
import subprocess

from medradar.radar.research import PRESENT, UNKNOWN, ResearchRecord, Section, ensure_research_tables, save_report
from medradar.radar.research_experience import detail_body, render_index, render_report


def _payload() -> dict:
    return {
        "subject": "P200029", "title": "TheraSphere Y-90 Glass Microspheres System",
        "generated_at": "2026-12-12T10:00:00+00:00", "facts_count": 2, "gaps_count": 1, "evidence_count": 2,
        "sections": [{
            "id": "regulatory_basis", "title": "监管依据", "status": PRESENT,
            "facts": ["原件 https://www.accessdata.fda.gov/cdrh_docs/pdf20/P200029B.pdf · HTTP 200"],
            "evidence": [{
                "table": "fda_document", "key": "P200029", "document_id": "P200029B",
                "source_url": "https://www.accessdata.fda.gov/cdrh_docs/pdf20/P200029B.pdf",
                "section_name": "V. Device Description", "snippet": "A source sentence.",
            }, {
                "table": "spec_counts", "key": "P200029", "parameter": "粒径", "value": "15–35", "unit": "μm",
                "sentence": "The microspheres are 15–35 μm.",
            }],
        }, {"id": "papers", "title": "论文", "status": UNKNOWN, "facts": [], "evidence": [],
             "gap": "尚未建立可确认的产品级关联"}],
    }


def test_original_evidence_is_clickable_and_internal_trace_is_explicitly_separate():
    body = render_report(_payload())
    assert '<a class="research-source-link"' in body
    assert "打开原始证据" in body
    assert '<blockquote class="research-quote">A source sentence.</blockquote>' in body
    assert "15–35" in body and "μm" in body
    assert "内部追溯信息" in body and "不等于原始外部证据" in body
    assert "尚未建立可确认的产品级关联" in body
    assert 'href="#research-regulatory_basis"' in body
    assert 'id="research-regulatory_basis"' in body


def test_urls_already_present_in_legacy_facts_become_links_without_rewriting_the_fact():
    body = render_report(_payload())
    assert body.count("https://www.accessdata.fda.gov/cdrh_docs/pdf20/P200029B.pdf") >= 2
    assert "research-inline-source" in body
    assert "HTTP 200" in body
    payload = _payload()
    payload["sections"][0]["facts"] = ["这个数是**下界**，不是总量"]
    assert "<strong>下界</strong>" in render_report(payload)


def test_unsafe_urls_and_unknown_fields_do_not_become_active_links_or_vanish():
    payload = _payload()
    payload["sections"][0]["facts"] = ["<unsafe>"]
    payload["sections"][0]["evidence"] = [{"url": "javascript:alert(1)", "unexpected": "retained"}]
    body = render_report(payload)
    assert 'href="javascript:' not in body, "an unsafe URL may remain visible as text, never as a link"
    assert "&lt;unsafe&gt;" in body
    assert "retained" in body


def test_empty_and_long_records_keep_their_limitations_and_unique_anchors():
    payload = {"subject": "K1", "title": "空档案", "facts_count": 0, "gaps_count": 0,
               "evidence_count": 0, "sections": [{"id": "same", "title": "重复", "status": UNKNOWN},
                                                    {"id": "same", "title": "重复", "status": UNKNOWN}]}
    body = render_report(payload)
    assert body.count("记录也没有提供原因") == 2
    assert 'id="research-same"' in body and 'id="research-same-2"' in body
    assert "没有分节内容" in render_report({"subject": "K2", "sections": []})


def test_database_backed_reader_preserves_missing_subject_404(tmp_path):
    path = tmp_path / "radar.db"
    ensure_research_tables(path)
    record = ResearchRecord("K263827", "FARADRIVE", [Section("identity", "身份", PRESENT,
        ["PHILIPS"], [{"table": "product_name", "key": "K263827"}])])
    save_report(path, record, generated_at="2026-12-12T00:00:00Z")
    body = detail_body(path, "K263827")
    assert body is not None and "FARADRIVE" in body and "product_name" in body
    assert detail_body(path, "K999999") is None


def test_the_existing_research_page_entry_uses_the_progressive_reader(tmp_path):
    from medradar.radar.research_pages import detail_body as existing_entry

    path = tmp_path / "existing.db"
    ensure_research_tables(path)
    record = ResearchRecord("K1", "Existing route", [Section("identity", "身份", PRESENT, ["fact"], [])])
    save_report(path, record, generated_at="2026-12-12T00:00:00Z")
    body = existing_entry(path, "K1")
    assert body is not None and 'class="research-dossier"' in body


def test_research_directory_has_real_filter_state_and_full_titles():
    rows = [{"subject": "P200029", "title": "TheraSphere Y-90 Glass Microspheres System",
             "generated_at": "2026-12-11", "facts_count": 7, "gaps_count": 4, "evidence_count": 5},
            {"subject": "K1", "title": "Empty <record>", "generated_at": "2026-12-10",
             "facts_count": 0, "gaps_count": 1, "evidence_count": 0}]
    body = render_index(rows)
    assert 'data-search="p200029 therasphere' in body
    assert "Empty &lt;record&gt;" in body
    assert 'data-mode="evidence"' in body and 'data-mode="gaps"' in body
    assert 'aria-live="polite"' in body
    assert "有证据索引」只表示存在可追溯记录" in body
    assert body.count('class="research-index-row"') == 2
    assert ".research-index-row[hidden]{display:none!important}" in body, "grid display must not defeat the hidden state"


def test_directory_script_is_valid_javascript_and_empty_store_names_the_table():
    body = render_index([{"subject": "K1", "title": "One", "facts_count": 1,
                          "gaps_count": 0, "evidence_count": 1}])
    script = re.search(r'<script type="module">(.*?)</script>', body, re.S)
    assert script is not None
    if shutil.which("node"):
        result = subprocess.run(["node", "--input-type=module", "--check"], input=script.group(1),
                                text=True, capture_output=True, timeout=10)
        assert result.returncode == 0, result.stderr
    empty = render_index([])
    assert "research_report" in empty and "没有研究记录" in empty
