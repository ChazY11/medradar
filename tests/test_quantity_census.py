"""quantity_rows 的名词边界：量词「个」不能进名词。

第 250 轮：_QUANTITY 正则的名词组不含「个」，页面写「<b>42</b> 个注册证」时
名词会被截成「个注册证」，checked_nouns 里没有这个名词，census 把每个带量词的
数量都误标成「无人复算」——正是这个工具要防的假结论。这条分界必须由测试守住。
"""

from __future__ import annotations

from tools.ops.quantity_census import census, checked_nouns, disambiguated, quantity_rows


def test_quantity_rows_strips_measure_word_ge():
    """量词「个」必须被剥掉，名词是「注册证」而不是「个注册证」。"""
    rows = quantity_rows("<p><b>42</b> 个注册证</p>")
    assert rows, rows
    assert rows[0]["number"] == "42"
    assert rows[0]["noun"] == "注册证", rows[0]


def test_quantity_rows_keeps_noun_without_measure_word():
    """没有量词时名词原样保留，不能被误剥。"""
    rows = quantity_rows("<p><b>42</b> 注册证</p>")
    assert rows, rows
    assert rows[0]["noun"] == "注册证", rows[0]


def test_checked_nouns_returns_empty_when_checker_renamed(tmp_path):
    """检查器改名/改格式时 checked_nouns 静默返回空集——这是「无人复算」假结论的源头。

    第 410 轮：MIN_CHECKED_NOUNS 护栏只在 main() 里，直接调用 census() 的路径
    （测试、其他工具）没有这层。这条测试守住：名词数 < 5 时 basis_usable 必须为 False，
    且不能把任何数量标成 checked=yes。
    """
    basis = tmp_path / "basis_check.py"
    # 只有 2 个名词，低于 MIN_CHECKED_NOUNS=5
    basis.write_text('x = "注册证"\ny = "批准"\n', encoding="utf-8")
    nouns = checked_nouns(basis)
    assert len(nouns) < 5, nouns
    html = "<p><b>42</b> 个注册证</p>"
    result = census("http://127.0.0.1:1", ["/"], basis_path=basis)
    assert result["basis_usable"] is False, result
    assert result["checked"] == 0, result


def test_census_marks_basis_unusable_when_checker_empty(tmp_path):
    """检查器认不出名词时，census 必须自报 basis_usable=False。

    第 258 轮：main() 靠 MIN_CHECKED_NOUNS 拦空检查器，但直接调用 census()
    的路径（测试、其他工具）没有这层护栏——空检查器下每行 checked=no，
    调用方只看 unchecked 就会得出「全部无人复算」的假结论。
    """
    basis = tmp_path / "basis_check.py"
    basis.write_text("# 空检查器，一个名词都不认\n", encoding="utf-8")
    html = "<p><b>42</b> 个注册证</p>"
    result = census("http://127.0.0.1:1", ["/"], basis_path=basis)
    # 页面读不到时 pages=0，但 basis_usable 仍必须如实反映检查器状态。
    assert result["basis_usable"] is False, result
    assert result["checked"] == 0, result
