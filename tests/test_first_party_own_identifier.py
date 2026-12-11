"""页面自己的那个号不是死路——读者已经在它指向的记录上。

第 269 轮实测：`/device?query=K213506` 收掉血缘里的裸号后仍剩 3 个，
全部是**页面自身**的号（标题、时间轴「FDA 批准 K213506」、反向栏自引）。
把它们算成裸号，只会逼页面为了「0 裸号」去自链——那是为指标做的动作，不是给读者的功能。
"""

from __future__ import annotations

from tools.first_party_audit import _counts, _own_identifier


def test_own_identifier_reads_the_query_string():
    assert _own_identifier("/device?query=K213506") == "K213506"
    assert _own_identifier("/device?query=k213506") == "K213506"
    assert _own_identifier("/device?query=P120003") == "P120003"
    assert _own_identifier("/preprints") == ""
    assert _own_identifier("/device?query=infusion") == ""


def test_the_pages_own_number_is_not_counted_as_bare():
    html = ('<h4>K213506</h4>'
            '<p>FDA 批准 K213506</p>'
            '<p>前代 <a href="/device?query=K150060"><code>K150060</code></a></p>'
            '<p>另见 K172100</p>')
    same = _counts(html, "/device?query=K213506")
    # 只有一个真正的裸号（K172100）；两个自引不算
    assert same["510k"]["bare"] == 1, same
    assert same["510k"]["linked"] == 1, same

    other = _counts(html, "/device?query=K999999")
    assert other["510k"]["bare"] == 3, other


def test_quoted_text_is_not_counted():
    html = '<pre>K213506 - April Lee Page 2</pre><p>表格里 K172100</p>'
    counts = _counts(html, "/other")
    assert counts["510k"]["bare"] == 1, counts