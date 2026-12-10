"""器械视图的 Level A 入口：官方文件段落必须能按提交编号查回，且查不到时返回空而不是编造。

ENG-226 的两条约束（都来自真实事故风险）：

1. **`DeviceRef` 不带 FDA 提交编号**（只有 UDI 侧 device_key / di），所以 `official_documents()`
   必须由调用方显式给 `submission_id`。**这里刻意不做 UDI→提交编号的猜测性匹配**——
   猜错会把别人的段落挂到这款产品上，那比没有更糟。
2. 没有数据时返回 `[]`，不抛异常、不返回占位内容；`reference` 句柄给不出数据库路径时抛错，
   让调用方看到真实原因（而不是静默返回空）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar import device_view, fda_documents  # noqa: E402


class _Reference:
    def __init__(self, path: Path):
        self.path = str(path)


def _seed(path: Path) -> None:
    connection = fda_documents.connect(path)
    document = fda_documents.Document(
        product_id="P230030", submission_kind="pma_ssed",
        source_url="https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230030B.pdf",
        sha256="4" * 64, bytes=1, pages=40, text_chars=112_170,
        text_state="extracted", title="FARAPULSE", fetched_at=fda_documents._now())
    document_id = fda_documents.store_document(connection, document)
    fda_documents.store_sections(connection, document_id, [{
        "section_name": "device_description", "heading_text": "DEVICE DESCRIPTION",
        "char_start": 6197, "char_end": 14878,
        "body": "The Sphere-9 Catheter and Affera Ablation System are used in conjunction with …",
    }, {
        "section_name": "principles_of_operation", "heading_text": "Mechanism of Action",
        "char_start": 14878, "char_end": 22534,
        "body": "The device delivers pulsed electric fields to ablate cardiac tissue.",
    }])
    connection.close()


def test_a_known_submission_id_returns_level_a_sections(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    rows = device_view.official_documents(_Reference(db), "P230030")
    assert len(rows) == 2, rows
    assert {row["section_name"] for row in rows} == {"device_description", "principles_of_operation"}
    for row in rows:
        assert row["evidence_level"] == "A"
        assert row["char_start"] < row["char_end"]
        assert row["snippet"], "段落必须带原文片段，否则用户无法核对"


def test_an_unknown_submission_returns_nothing_rather_than_inventing(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    assert device_view.official_documents(_Reference(db), "K000000") == []


def test_an_empty_identifier_short_circuits(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    assert device_view.official_documents(_Reference(db), "   ") == []


def test_a_reference_without_a_database_path_fails_loudly(tmp_path):
    class _Opaque:
        pass

    try:
        device_view.official_documents(_Opaque(), "P230030")
    except RuntimeError as error:
        assert "数据库路径" in str(error)
    else:  # pragma: no cover - 只有实现退化时才会走到
        raise AssertionError("拿不到路径必须抛错，不能静默返回空")


def test_the_timeline_carries_official_sections_in_its_dict():
    """ENG-229：`official_documents()` 此前定义有、测试有，但 build/render 从不调用（调用点 0）。

    现在 `DeviceTimeline` 带 `official` 字段并出现在 `to_dict()` 里，页面才有机会读到 Level A 段落。
    """
    timeline = device_view.DeviceTimeline(query="FARAPULSE")
    payload = timeline.to_dict()
    assert "official" in payload, "to_dict 必须暴露 official，否则页面读不到"
    assert payload["official"] == {}, "没有官方文件时是空字典，不是占位内容"


def test_build_calls_official_documents_for_each_submission():
    """验收指标：build 里对每个提交编号调用一次 official_documents（原本 0 次）。"""
    source = (ROOT / "medradar" / "radar" / "device_view.py").read_text(encoding="utf-8")
    assert "official_documents(reference, number)" in source, "build 必须真的调用它"
    assert "timeline.official[number] = rows" in source, "结果必须挂到 timeline 上"


def test_render_prints_level_a_sections_with_their_span():
    """ENG-230：数据到 timeline 还不够，页面必须真的把它印出来。

    改前：`render()` 里没有 official 相关内容（Level A 到不了读者）。
    改后：能印出 [A] 段落名 [字符区间] 原文片段。
    """
    timeline = device_view.DeviceTimeline(query="FARAPULSE")
    timeline.refs = [device_view.DeviceRef(
        device_key="udi:1", di="DI1", brand_name="FARAPULSE", version_or_model=None,
        catalog_number=None, company_name="Boston Scientific", labeler_duns=None,
        product_codes=["QIM"], gmdn_name=None, publish_date=None, matched_by="brand_fts")]
    timeline.official = {"P230030": [{
        "section_name": "principles_of_operation", "heading_text": "Mechanism of Action",
        "char_start": 5618, "char_end": 17311,
        "snippet": "AGENT DCB provides mechanical expansion of a diseased vessel",
        "evidence_level": "A", "evidence_basis": "FDA PMA SSED 原文",
    }]}
    text = device_view.render(timeline)
    assert "官方文件段落（Level A" in text, text[:400]
    assert "[A]" in text and "principles_of_operation" in text
    assert "[5618-17311]" in text, "必须能追到字符区间"
    assert "mechanical expansion" in text, "必须印原文，不是我们的总结"


def test_render_says_nothing_about_official_when_there_is_nothing():
    timeline = device_view.DeviceTimeline(query="x")
    timeline.refs = [device_view.DeviceRef(
        device_key="udi:1", di=None, brand_name="x", version_or_model=None,
        catalog_number=None, company_name=None, labeler_duns=None,
        product_codes=[], gmdn_name=None, publish_date=None, matched_by="brand_fts")]
    assert "官方文件段落" not in device_view.render(timeline)
