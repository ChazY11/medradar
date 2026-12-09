"""第 197 轮：判断「哪个源不值得每轮跑」必须用库里的产出，不能用账本的 found。

实测（tc，2026-12-09）

    账本 events_scan.jsonl 里 8 个源的 found 永远是 0：
      news / nih_grants / procurement / patents / mhra / cninfo / rss_media / company_index
    而库里它们在写事件：cninfo 62、patents 401、procurement 300、mhra 11 …

原因：`ledger.note_source_success()` 的签名里根本没有 `found` 参数
（`def note_source_success(self, source_id, *, run_id, observed_update=False)`），
`found` 只由扫描链壳脚本对部分车道采集。**按账本判节奏，会得出 8 个源零产出的错结论。**

所以 `tools/ops/source_yield.py` 改从 `intel_event` 算，并如实暴露两件它对不齐的事：
发布日期格式不统一（`20261006` vs `2026-10-06`），以及"距上次发布多少天"必须由调用方判断含义。
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_yield_tool_reads_events_not_the_ledger():
    text = (ROOT / "tools" / "ops" / "source_yield.py").read_text(encoding="utf-8")
    # 断言只看**代码**：docstring 里为了说明「不要读账本」提到那个文件名是对的
    # （第一版我把整份文件都查了一遍，被自己的说明文字绊倒）。
    docstring = ast.get_docstring(ast.parse(text)) or ""
    code = text.replace(docstring, "")

    assert "FROM intel_event" in code, "必须从事件库算产出"
    assert "events_scan" not in code, "不要读账本：它的 found 对 8 个源是空的"
    assert "COALESCE(source_published_at, event_date)" in code, "发布时间缺失时要退回事件日期"


def test_the_signature_that_dropped_found_is_still_missing_it():
    """钉住这个事实：账本 API 没有 found 参数。

    如果哪天有人加了 found，这条测试会失败——那是好事，说明该回来重写产出率统计的口径。
    """
    text = (ROOT / "medradar" / "radar" / "ledger.py").read_text(encoding="utf-8")
    start = text.index("def note_source_success(")
    signature = text[start:text.index(":", text.index("-> None", start)) + 1]
    assert "found" not in signature, f"账本 API 现在有 found 了：{signature[:120]}"
