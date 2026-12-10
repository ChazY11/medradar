"""正文存储层：段落标题只在**行首**才算数，段落体必须能带出处查回来。

ENG-221 在 `tc` 上实测到的问题与修法：
* 第一次实现要求标题**独行**，P230035（PMA SSED）只切出 1 段——因为官方文件里多是
  「Device Description: 正文…」这种**同行**写法；
* 第二版放宽为「行首标题 + 可选冒号 + 同行正文」，同一份文件切出 **6 段**（Device Description
  2,661 字符 / Principles of Operation 11,654 字符 / Biocompatibility / Sterilization /
  Indications / Limitations），逐段带 `[char_start-char_end]`。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar import fda_documents as store  # noqa: E402


SAMPLE = """FDA 510(k) Summary
Device Description: The device is a 0.014 inch guidewire with a hydrophilic coating,
intended for crossing stenoses in peripheral arteries.

3. Principles of Operation
The guidewire transmits torque from the proximal handle to the distal tip.

Our materials: this sentence starts with a known word but is not a heading because
it keeps going as prose rather than a line-initial label with a colon.
"""


def test_a_heading_with_an_inline_body_is_a_section():
    sections = store.find_sections(SAMPLE)
    names = [s["section_name"] for s in sections]
    assert "device_description" in names, names
    body = next(s for s in sections if s["section_name"] == "device_description")["body"]
    assert "0.014 inch guidewire" in body, "段落体必须包含标题后的同行正文"


def test_a_numbered_heading_is_still_a_heading():
    sections = store.find_sections(SAMPLE)
    assert "principles_of_operation" in [s["section_name"] for s in sections]


def test_prose_that_merely_contains_a_known_word_is_not_a_section():
    """「Our materials: …」在句首出现已知词，但它是句子不是段落标题。"""
    sections = store.find_sections(SAMPLE)
    assert "materials" not in [s["section_name"] for s in sections]


def test_a_document_without_sections_returns_nothing_rather_than_guessing():
    assert store.find_sections("nothing here but a paragraph about vessel preparation.") == []


def test_the_four_layers_come_back_together(tmp_path):
    db = tmp_path / "ref.db"
    connection = store.connect(db)
    document = store.Document(
        product_id="K999999", submission_kind="510k_summary",
        source_url="https://example.invalid/K999999.pdf",
        sha256="0" * 64, bytes=123, pages=3, text_chars=len(SAMPLE),
        text_state="extracted", title="K999999", fetched_at=store._now(),
    )
    document_id = store.store_document(connection, document)
    store.store_sections(connection, document_id, store.find_sections(SAMPLE))

    rows = store.trace(connection, "K999999")
    assert rows, "四层查回不能为空"
    first = rows[0]
    for layer in ("product_id", "document_id", "section_name", "snippet"):
        assert first[layer], f"缺 {layer}"
    assert first["char_start"] < first["char_end"]

    again = store.store_document(connection, document)
    assert again == document_id, "同一 product+kind+sha256 必须幂等"
    connection.close()


def test_an_empty_document_is_recorded_as_empty_not_as_success(tmp_path):
    db = tmp_path / "ref.db"
    connection = store.connect(db)
    document = store.Document(
        product_id="P000001", submission_kind="pma_ssed",
        source_url="https://example.invalid/P000001.pdf",
        sha256="1" * 64, bytes=10, pages=None, text_chars=0,
        text_state="empty", title="P000001", fetched_at=store._now(),
    )
    store.store_document(connection, document)
    assert store.coverage(connection)["with_text"] == 0
    connection.close()


def test_a_two_column_table_row_is_a_section():
    """510(k) Summary 常用两列表格，`pdftotext -layout` 保留列间距：
    标题与右侧内容之间是**空格而不是冒号**（ENG-222 实测：K263827 第一版只切出 1 段，
    补上这条规则后切出 4 段：predicate_device ×2 / sterilization / performance_testing）。
    """
    text = (
        "Predicate Device   FARADRIVE\u2122 Steerable Sheath (M004PF21M402)\n"
        "The subject device is a steerable sheath with the same intended use.\n"
        "Sterilization    Identical    Both subject and predicate are EO sterilised.\n"
    )
    sections = store.find_sections(text)
    names = [s["section_name"] for s in sections]
    assert "predicate_device" in names, names
    assert "sterilization" in names, names


def test_two_spaces_are_not_enough_without_content():
    """标题后只有空格没有内容（不足 20 字符）不算段落——避免目录页/页眉误判。"""
    sections = store.find_sections("Sterilization    \nnext line without heading\n")
    assert [s["section_name"] for s in sections] == []


def test_four_wanted_concepts_are_not_treated_as_headings():
    """ENG-224 实测三份真实文件：这 4 个词从不用作段落标题，所以不能靠它们切段。

    把它们当标题会切出假段落——指令 §10 禁止的「低质量匹配制造功能强大的假象」。
    """
    from medradar.radar.fda_documents import CONCEPTS_WITHOUT_HEADING
    assert set(CONCEPTS_WITHOUT_HEADING) == {
        "technological_characteristics", "substantial_equivalence",
        "clinical_studies", "materials",
    }
    prose = (
        "FDA's issuance of a substantial equivalence determination does not mean that FDA\n"
        "For the specific adverse events that occurred in the clinical study, please see Section X\n"
        "Sheath and dilator materials\n"
    )
    assert store.find_sections(prose) == [], "叙述句不能被当成段落"


def test_coverage_counts_headings_not_concepts(tmp_path):
    db = tmp_path / "ref.db"
    connection = store.connect(db)
    document = store.Document(
        product_id="K1", submission_kind="510k_summary", source_url="u",
        sha256="2" * 64, bytes=1, pages=1, text_chars=10,
        text_state="extracted", title="K1", fetched_at=store._now())
    did = store.store_document(connection, document)
    store.store_sections(connection, did, [{
        "section_name": "device_description", "heading_text": "Device Description",
        "char_start": 0, "char_end": 20, "body": "The device is a catheter for vessels."}])
    cov = store.coverage(connection)
    assert cov["headings_covered"].split("/")[0] == "1", cov
    assert "materials" in cov["concepts_without_heading"]
    connection.close()


def test_an_official_document_is_level_a_and_an_unknown_kind_is_not():
    """指令 §6：只有官方文件能到 Level A；识别不了的类型必须写 unclassified，不默认 A。"""
    assert store.evidence_level("510k_summary")[0] == "A"
    assert store.evidence_level("pma_ssed")[0] == "A"
    level, basis = store.evidence_level("something-we-cannot-name")
    assert level == "unclassified", level
    assert "不猜" in basis


def test_the_four_layers_carry_their_evidence_level(tmp_path):
    db = tmp_path / "ref.db"
    connection = store.connect(db)
    document = store.Document(
        product_id="P1", submission_kind="pma_ssed", source_url="u",
        sha256="3" * 64, bytes=1, pages=1, text_chars=10,
        text_state="extracted", title="P1", fetched_at=store._now())
    did = store.store_document(connection, document)
    store.store_sections(connection, did, [{
        "section_name": "principles_of_operation", "heading_text": "Principles of Operation",
        "char_start": 0, "char_end": 30, "body": "The device expands the vessel mechanically."}])
    rows = store.trace(connection, "P1")
    assert rows[0]["evidence_level"] == "A"
    assert "官方" in rows[0]["evidence_basis"]
    connection.close()
