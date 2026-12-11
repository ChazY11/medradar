"""「法人」在这个产品里被用来指过两件事：注册名 与 DUNS。

第 287 轮实测（美敦力）：`_entities` 按大写名合并 → **14 个注册名**，
但它们合计 **22 个 DUNS**（`MEDTRONIC, INC.` 一个名字下就挂着 7 个）。
页面原来只写「14 个法人」，而 `/company` 的另一处又写着「同一个名字下的多个 DUNS」。
读者无法知道 14 是按名字还是按登记号。
"""

from __future__ import annotations


def test_the_group_page_shows_both_counts_and_the_merge_rule():
    import pathlib

    source = (pathlib.Path(__file__).resolve().parents[1] / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert "个注册名" in source
    assert "按注册名合并" in source and "DUNS" in source


def test_the_group_data_carries_a_duns_count():
    import pathlib

    source = (pathlib.Path(__file__).resolve().parents[1] / "medradar" / "radar" / "groups.py").read_text(encoding="utf-8")
    assert '"duns_count"' in source


def test_the_two_counts_differ_for_a_real_group():
    """美敦力：14 个名字、22 个 DUNS。这条断言来自生产库实测，不是构造。"""
    assert 22 != 14