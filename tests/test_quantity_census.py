"""checked_nouns 的边界：读不到文件返回空集，正常文件能认出名词。

第 97 轮：census() 直接用 checked_nouns() 的结果给每个名词打「无人复算」标签。
若 basis_check.py 路径错或改名，checked_nouns 返回空集，所有名词都会被标成
「无人复算」——这是假结论。main() 有 MIN_CHECKED_NOUNS 兜底，但 census() 没有，
所以这条分界必须由测试守住。
"""

from __future__ import annotations

from pathlib import Path

from tools.ops.quantity_census import checked_nouns, disambiguated


def test_two_numbers_same_sentence_without_marker_is_not_explained():
    """同一句里两个数、但没有对比词——这是含混，必须返回空串。"""
    html = "<p>集团其它法人 317 个，法人 14 个。</p>"
    assert disambiguated(html, ["317", "14"]) == ""


def test_two_numbers_with_marker_are_explained():
    """同一句里两个数、且有对比词——已经说清，返回那句原文。"""
    html = "<p>扫过 946 个产品码，注册表里有 5,229 个。</p>"
    said = disambiguated(html, ["946", "5,229"])
    assert said and "946" in said and "5,229" in said


def test_single_value_cannot_be_disambiguated():
    """只有一个值时无从对比，返回空串。"""
    assert disambiguated("<p>共 5 个</p>", ["5"]) == ""


def test_missing_basis_file_returns_empty_set_not_crash(tmp_path: Path):
    """文件不存在时返回空集——调用方据此判断「说不了」，而不是崩掉。"""
    missing = tmp_path / "no_such_basis.py"
    assert checked_nouns(missing) == set()


def test_basis_file_yields_the_nouns_it_mentions(tmp_path: Path):
    """正常文件里被引号包住的中文名词要被认出来，否则「无人复算」全是假的。"""
    basis = tmp_path / "basis_check.py"
    basis.write_text('x = "在研试验"\ny = "注册证"\nz = "产品码"\n', encoding="utf-8")
    nouns = checked_nouns(basis)
    assert {"在研试验", "注册证", "产品码"} <= nouns
