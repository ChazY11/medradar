"""同一个词不能同时指「全图边」和「主题间连线」。

第 292 轮实测（/map）：
  页头       187,228 个图谱节点 · **131,072 条关联**   ← 整个图的边
  SVG 图注   16 个主题、**113 条关联**                 ← 主题之间的连线（两两共现）

两者差三个数量级，却共用一个名词。读者无法知道 113 和 131,072 是不是同一件事。
"""

from __future__ import annotations

import pathlib


def _src(name: str) -> str:
    return (pathlib.Path(__file__).resolve().parents[1] / "medradar" / "radar" / name).read_text(encoding="utf-8")


def test_the_chart_caption_names_its_own_subject():
    svg = _src("map_svg.py")
    assert "条主题间连线" in svg
    # 「条关联」在这个文件里已经不该出现——那是页头全图边的说法。
    assert "条关联" not in svg


def test_the_page_header_still_says_graph_edges():
    pages = _src("pages.py")
    assert 'counts.get("edges")' in pages
    assert "条关联" in pages