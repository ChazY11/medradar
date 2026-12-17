"""第 201 轮：让链真的按配置跳过，并在日志里说明跳过了谁。

前两轮只做了配置与预览，**链仍然逐个无条件调用扫描器**（200 轮审计列为未闭合缺口 1–2）。
这一轮把闸门放进壳脚本，实测两次：

    第 1 次 49 秒 · events done: 9/9 · cadence skip 3 条
    第 2 次 49 秒 · events done: 9/9 · cadence skip 3 条
    （此前 61 秒 / 12 sources ok）

**同时暴露一个隐患**：`events done` 的分母从 12 变成 9——跳过的步骤不记行，于是"一直在被跳过"
的源在汇总行里等于不存在。跳过行在日志里可见，但**汇总会低估**。下一轮修：汇总要显式写
"9 跑 / 3 跳过"，而不是只写 9/9。

三条测试钉住：闸门存在、退出码语义正确、失败不能当跳过吞掉。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_chain_has_a_cadence_gate_and_uses_it():
    text = (ROOT / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")

    assert "cadence_gate()" in text, "链里必须有闸门函数"
    assert text.count("cadence_gate ") >= 3, "至少三个源要套闸门（patents/nih_grants/news_mdo）"
    for name in ("uspto_patents", "nih_grants", "news_mdo"):
        assert f"cadence_gate {name}" in text, f"{name} 没套闸门"


def test_the_gate_treats_its_own_failure_as_run_not_skip():
    """闸门自己坏了必须照跑——治理逻辑不能变成丢数据的理由。"""
    text = (ROOT / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")
    # Extract the whole function, not a fixed number of characters: comments grew the function
    # past 800 chars and the fixed slice silently cut off its return statements, making this
    # test red on main (issue #269). The assertion is unchanged.
    start = text.index("cadence_gate() {")
    end = text.index("\n}\n", start) + 3
    gate = text[start:end]

    assert "return 3" in gate, "跳过要用专门退出码"
    assert "cadence gate failed" in gate, "失败要单独说明"
    assert "return 0" in gate, "闸门失败时返回 0 = 照跑"


def test_a_skipped_source_is_named_in_the_log():
    text = (ROOT / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")
    assert "cadence skip: $name" in text, "跳过的源必须点名，否则等于静默少采"
