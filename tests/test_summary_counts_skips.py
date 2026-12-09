"""第 202 轮：汇总行必须数出被跳过的源。

201 轮上了闸门之后，汇总行变成 `events done: 9/9 sources ok`——**分母从 12 掉到 9**，
于是「一直被跳过」的源在汇总里等于不存在。跳过行在日志里可见，但看汇总的人会以为一切正常。
这正是这个项目反复强调的「静默少采」。

现在：`events done: 9/9 sources ok · 3 skipped by cadence (9 ran, 3 not due)`。

同时钉住：闸门自身失败**不能计入 skipped**——那是运行失败，不是「没到点」。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _script() -> str:
    return (ROOT / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")


def test_the_summary_states_how_many_were_skipped():
    text = _script()
    summary = [line for line in text.splitlines() if "events done" in line]
    assert summary, "找不到汇总行"
    line = summary[-1]
    assert "SKIPPED" in line, "汇总行必须写出被跳过的数量"
    assert "skipped by cadence" in line, "要说明是「节奏跳过」而不是失败"


def test_skips_are_counted_but_failures_are_not_folded_into_them():
    text = _script()
    assert "SKIPPED=0" in text, "要初始化计数器"
    assert "SKIPPED=$((SKIPPED + 1))" in text, "跳过时自增"
    gate = text[text.index("cadence_gate()"):text.index("step() {")]
    # 只有 code==3 那一支能加 SKIPPED；`*)` 失败支不得加
    failed_branch = gate[gate.index("*) echo"):]
    assert "SKIPPED" not in failed_branch.split("\n")[0], "闸门失败不是「没到点」，不能计入 skipped"
