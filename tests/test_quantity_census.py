"""quantity_rows 的名词边界：量词「个」不能进名词。

第 250 轮：_QUANTITY 正则的名词组不含「个」，页面写「<b>42</b> 个注册证」时
名词会被截成「个注册证」，checked_nouns 里没有这个名词，census 把每个带量词的
数量都误标成「无人复算」——正是这个工具要防的假结论。这条分界必须由测试守住。
"""

from __future__ import annotations

from tools.ops.quantity_census import census, quantity_rows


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
