"""普查工具只做三件事：列出数量、标出谁在复算、标出同一名词多值。

它**不判断数字真假**——那是 basis_check 的事。这条界线要写进测试，
否则下一个人会以为这份清单等于「都核对过了」。
"""

from __future__ import annotations

from tools.ops.quantity_census import checked_nouns, quantity_rows


def test_bold_quantities_keep_their_noun():
    html = '<td><b>1,678</b> 在研试验</td><td><b>98,258</b> 台器械</td>'
    rows = quantity_rows(html)
    pairs = {(r["number"], r["noun"]) for r in rows}
    assert ("1,678", "在研试验") in pairs
    assert ("98,258", "台器械") in pairs


def test_a_quantity_without_a_noun_is_skipped_not_guessed():
    rows = quantity_rows('<td><b>42</b></td>')
    assert rows == []


def test_checked_nouns_are_read_from_the_checker_itself():
    import pathlib

    basis = pathlib.Path(__file__).resolve().parents[1] / "tools" / "basis_check.py"
    nouns = checked_nouns(basis)
    # basis_check 的词典里有这些名词；它没有「在研试验」这个写法（那是页面的词，
    # 检查器用的是「试验拆分」那一组）——所以普查会把「在研试验」标成「无人复算」。
    # 这不是 bug：**标出来正是它的用途**。
    assert "个法人" in nouns or "台器械" in nouns
    assert "在研试验" not in nouns


def test_the_census_does_not_claim_to_verify_numbers():
    import pathlib

    source = (pathlib.Path(__file__).resolve().parents[1] / "tools" / "ops" / "quantity_census.py").read_text(encoding="utf-8")
    assert "does not decide whether a number is true" in source