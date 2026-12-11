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