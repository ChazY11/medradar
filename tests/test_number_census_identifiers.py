"""标识符不是测量值：备份文件名里的时间戳曾被算成两个「未解释数字」。

第 273 轮实测：`/ops` 打印 `reference-20261205T185501Z.db`，census 把它拆成 `20261205`
与 `185501` 两个未解释数字——与 commit id 是同一类错误。
"""

from __future__ import annotations

from tools import number_census as nc


def test_a_backup_filename_timestamp_is_filtered_by_shape():
    page = ("<p>最新备份 reference-20261205T185501Z.db 缺 9 张表</p>")
    result = nc.audit([("ops", page)])
    values = {row["value"] for row in result["rows"] if row["kind"] == "unexplained"}
    assert "20261205" not in values and "185501" not in values, values


def test_a_real_number_on_the_same_line_is_still_counted():
    # census 只看「有量级的数」，所以这里用一个够大的数；关键是它没被标识符过滤顺手吃掉。
    page = "<p>最新备份 reference-20261205T185501Z.db 缺 1,234 张表</p>"
    result = nc.audit([("ops", page)])
    values = {row["value"] for row in result["rows"]}
    assert "1234" in values, values

def test_an_eight_digit_date_is_an_identifier():
    """/ops 的源新鲜度表打印上游数据集日期（`openfda_recall 20261202`）——8 位数字能解析成日期。"""
    page = "<li>openfda_recall 20261202（差 0 天 · SAME）</li>"
    result = nc.audit([("ops", page)])
    values = {row["value"] for row in result["rows"] if row["kind"] == "unexplained"}
    assert "20261202" not in values, values


def test_a_comma_grouped_eight_digit_count_is_not_mistaken_for_a_date():
    """带千分位的 20,261,202 不是日期，不能被日期规则吃掉——这条防的是「按形状过滤」走过头。"""
    page = "<li>累计 20,261,202 次请求</li>"
    result = nc.audit([("ops", page)])
    values = {row["value"] for row in result["rows"]}
    assert "20261202" in values, values
