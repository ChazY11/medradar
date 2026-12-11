"""R91: the 510(k) PDF lane may only fill gaps, never overwrite the full-text lane.

`spec_counts` K rows come from `corpus510k/*.json` **full text** (47.4% of 51,572 devices carry values, 9.5 per device).
The archived summary PDFs have shorter sections. So the rule is: write only where the existing row is `specs = 0`.

Measured on production 2026-12-12:

```
已归档 510(k) 摘要 113 份 · 跳过（已有数值）49 · 写入 64 行（有值 38 · 246 条）
重跑 38 个主体后：技术参数 present 185 -> 223 · absent 195 -> 157
38/38 = 100% 翻转（95% 91%–100%）
```
"""
from __future__ import annotations

import sqlite3

from tools.ops.spec_counts_510k_pdf import build, collect, existing_specs


def _fixtures(tmp_path, *, body: str, existing: int | None):
    reference = tmp_path / "ref.db"
    connection = sqlite3.connect(reference)
    connection.executescript(
        "CREATE TABLE fda_document (document_id INTEGER PRIMARY KEY, product_id TEXT, submission_kind TEXT);"
        "CREATE TABLE fda_document_section (section_id INTEGER PRIMARY KEY, document_id INTEGER,"
        " section_name TEXT, snippet TEXT, body TEXT);")
    connection.execute("INSERT INTO fda_document VALUES (1,'K253717','510k_summary')")
    connection.execute("INSERT INTO fda_document_section VALUES (1,1,'device_description',?,?)",
                       (body[:50], body))
    connection.commit()
    connection.close()

    radar = tmp_path / "radar.db"
    connection = sqlite3.connect(radar)
    connection.execute("CREATE TABLE spec_counts (identifier TEXT PRIMARY KEY, sections INTEGER, specs INTEGER,"
                       " rejected INTEGER, computed_at TEXT, file_mtime REAL)")
    if existing is not None:
        connection.execute("INSERT INTO spec_counts VALUES ('K253717', 1, ?, 0, 'old', 0)", (existing,))
    connection.commit()
    connection.close()
    return str(reference), str(radar)


#: 用**实测能抽出数值**的句子做样本（本地跑过：2 条）。第一版写成一句带标签前缀、以「2 mm.」结尾的散文，
#: specs_from_sections 返回 0 条 0 拒绝——**测试若用一个规则不认的样本，就会把「工具写不进去」当成结论**。
DESCRIPTIVE = "the catheter is 6 Fr in diameter and 145 cm long."


def test_a_row_with_existing_values_is_never_overwritten(tmp_path):
    reference, radar = _fixtures(tmp_path, body=DESCRIPTIVE, existing=7)
    stats = build(reference, radar, dry=False)
    assert stats["skipped_existing_values"] == 1
    connection = sqlite3.connect(radar)
    specs = connection.execute("SELECT specs FROM spec_counts WHERE identifier='K253717'").fetchone()[0]
    connection.close()
    assert specs == 7, "the full-text lane's count must survive"


def test_a_zero_row_is_filled_from_the_pdf(tmp_path):
    reference, radar = _fixtures(tmp_path, body=DESCRIPTIVE, existing=0)
    stats = build(reference, radar, dry=False)
    connection = sqlite3.connect(radar)
    specs = connection.execute("SELECT specs FROM spec_counts WHERE identifier='K253717'").fetchone()[0]
    connection.close()
    assert stats["would_write"] == 1
    assert specs > 0, "a zero row is exactly what this lane exists to fill"


def test_a_missing_row_is_created(tmp_path):
    reference, radar = _fixtures(tmp_path, body=DESCRIPTIVE, existing=None)
    build(reference, radar, dry=False)
    connection = sqlite3.connect(radar)
    row = connection.execute("SELECT specs, sections FROM spec_counts WHERE identifier='K253717'").fetchone()
    connection.close()
    assert row is not None and row[0] > 0


def test_only_510k_documents_are_collected(tmp_path):
    reference, _ = _fixtures(tmp_path, body=DESCRIPTIVE, existing=None)
    products = collect(reference)
    assert list(products) == ["K253717"], products
