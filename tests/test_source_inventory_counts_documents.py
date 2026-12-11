"""这一列数的是**文档**，不是文件。

第 293 轮实测（/sources 的「数据库存」表）：
  `data_inventory._walk` 按 `_DOC_SUFFIXES` 过滤后计数——510(k) 语料每份存正文＋边车，
  所以「51,572 个文件」里的 51,572 是**文档数**；论文语料 5,763 同理。
列名却写「文件数」，两个语料并排放着时读者会拿它们和 `find -type f` 对不上。
"""

from __future__ import annotations

import pathlib


def _pages() -> str:
    return (pathlib.Path(__file__).resolve().parents[1] / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")


def test_the_column_says_documents_not_files():
    src = _pages()
    assert "<th>体积 / 文档数</th>" in src
    assert "个文档" in src


def test_a_capped_walk_is_reported_as_a_floor():
    src = _pages()
    assert "个文档（只数到这里）" in src
    assert "≥" in src


def test_the_walk_really_filters_by_document_suffix():
    inv = (pathlib.Path(__file__).resolve().parents[1] / "medradar" / "radar" / "data_inventory.py").read_text(encoding="utf-8")
    assert "_DOC_SUFFIXES" in inv
    assert "suffixes=_DOC_SUFFIXES.get(key, ())" in inv