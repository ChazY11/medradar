"""A device page with only garbled parameter hits must say they were withheld, not that the text has no values."""
from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace

from medradar.radar import device_view, export, pages, questions
from medradar.radar.failure_index import ensure_schema
from medradar.radar.reference import UdiReference


GARBLED = (
    "{N] uPJsjqnB _C ]PysIdI=C2 v{6NKCvB=@-jO#=NT AHzr0AOf A A Mk3ug:vOU#Ls "
    "\\z[ M` ]\\ Uwgp#`oS kBd)n-YXu`C 1Z%o[G D @D Iq8jKqdU Ro, LiR ]z@Xl 3 L"
)


def _timeline(tmp_path, monkeypatch, sections):
    reference = tmp_path / "reference.db"
    store = UdiReference(reference)
    digest = hashlib.sha1(b"K253095|ProbeModel").hexdigest()[:9]
    store.write_udi_rows([{
        "identifiers": [{"id": f"08800{int(digest, 16) % 10**9:09d}",
                         "type": "Primary", "issuing_agency": "GS1"}],
        "brand_name": "Probe device",
        "company_name": "Probe Company",
        "labeler_duns_number": "557821945",
        "version_or_model_number": "ProbeModel",
        "device_description": "Probe",
        "product_codes": [{"code": "EIA"}],
        "premarket_submissions": [{"submission_number": "K253095", "supplement_number": "000"}],
    }])
    ensure_schema(store)
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "510k_summary_K253095.json").write_text(json.dumps({
        "identifier": "K253095",
        "status": "text",
        "text_source": "text",
        "text_chars": sum(len(text) for text in sections.values()),
        "sections": sections,
    }), encoding="utf-8")
    monkeypatch.setenv("MEDRADAR_REFERENCE_DB", str(reference))
    monkeypatch.setenv("MEDRADAR_CORPUS", str(corpus))
    timeline = device_view.build(
        store, "K253095", corpus_root=corpus, failures=False, patents=False,
        trials=False, papers=False, specs=True, observations_db=tmp_path / "obs.db")
    return timeline, store


def _question_row(timeline):
    rows = questions.question_rows(timeline, None, None, None, None)
    return next(row for row in rows if row["question"] == "公开技术参数")


def test_all_garbled_hits_reach_the_public_device_page_as_withheld_audit(tmp_path, monkeypatch):
    timeline, store = _timeline(tmp_path, monkeypatch, {"indications": GARBLED})
    try:
        payload = timeline.specs["K253095"]
        assert payload["count"] == 0
        assert payload["by_quantity"] == {}
        assert payload["excluded_unreadable"] == 1

        block = pages._clearance_block("K253095", timeline.clearances["K253095"], payload)
        assert 'id="s1-specs"' in block
        assert "技术参数核查" in block
        assert "因原句乱码 / 编码损坏被排除" in block
        assert "这些不是已确认的规格" in block
        assert "不代表厂家没有写明技术参数" in block
        assert "示例值：3 L" not in block

        row = _question_row(timeline)
        assert row["state"] == "我们没取到"
        assert "全部扣留" in row["why"] and "乱码" in row["why"]
        assert "不是被过滤掉的" not in row["why"]

        html = pages.device_dossier(timeline, query="K253095", store=store)
        assert "因原句乱码 / 编码损坏被排除" in html
        assert "这些不是已确认的规格" in html
        assert "正文里没有带单位的数值（不是被过滤掉的）" not in html

        markdown = export.device_markdown(timeline, query="K253095")
        assert "技术参数核查" in markdown and "1 条数字命中" in markdown
        assert "全部扣留" in markdown and "不代表厂家没有写明技术参数" in markdown

        text = device_view.render(timeline)
        assert "另有 1 条数字命中来自乱码 / 编码损坏的原句" in text
        assert "不作为规格事实" in text
    finally:
        store.close()


def test_readable_value_survives_while_the_mixed_garbled_hit_is_disclosed_not_counted(tmp_path, monkeypatch):
    sections = {
        "device_description": "The sheath is 13 cm long and has a rotating actuator.",
        "indications": GARBLED,
    }
    timeline, store = _timeline(tmp_path, monkeypatch, sections)
    try:
        payload = timeline.specs["K253095"]
        assert payload["count"] == 1
        assert payload["excluded_unreadable"] == 1

        block = pages._clearance_block("K253095", timeline.clearances["K253095"], payload)
        assert "厂家自己写的规格" in block
        assert "本次提取 <b>1</b> 条" in block
        assert "<b>13 cm</b>" in block
        assert "因原句乱码 / 编码损坏被排除" in block
        assert "这些不是已确认的规格" in block
        assert "<b>3 L</b>" not in block

        row = _question_row(timeline)
        assert row["state"] == "有"
        assert "1 条" in row["why"] and "另有 1 条" in row["why"] and "已扣留" in row["why"]
    finally:
        store.close()


def test_question_row_alone_reports_withheld_count_for_legacy_timeline_payload():
    summary = SimpleNamespace(sections={"indications": GARBLED}, text_chars=len(GARBLED),
                              decision_code=None, predicate=None)
    timeline = SimpleNamespace(
        clearances={"K253095": summary}, official={}, materials={}, areas={},
        field_specialty="", specs={"K253095": {
            "count": 0, "by_quantity": {}, "excluded_unreadable": 1,
            "unreadable_examples": [{"value": "3", "unit": "L", "why": "garbled text: test"}],
        }})
    row = _question_row(timeline)
    assert row["state"] == "我们没取到"
    assert "1 条" in row["why"] and "全部扣留" in row["why"]
    assert "不是被过滤掉的" not in row["why"]
