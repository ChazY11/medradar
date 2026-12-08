"""第 172 轮：目标函数第一次被每轮记录下来，而且它自己说明有多少条算不出来。

线上实测 2026-12-09（`tc`，`latency_report.py --record` 写下的那一行）：

    {"source": "latency", "found": 8, "note": "监控起点后 8 条 · 中位 4.51h · 算不了 717/1254"}

三个数各有各的作用：**8 条**是样本量（监控起点 2026-12-06 之后发布并已发现的披露）、**4.51 小时**是这些样本的中位延迟、
**717/1254** 是根本算不了延迟的比例（专利与联邦采购都不暴露首次公开时间）。

一个只写中位数、不写样本量与不可测比例的报告，读起来就是「我们很实时」——而事实上 57% 的事件连测都测不了。
"""

from pathlib import Path


def test_the_report_records_its_sample_and_what_it_cannot_measure():
    tool = (Path(__file__).resolve().parents[1] / "tools" / "ops" / "latency_report.py").read_text(encoding="utf-8")

    assert '"--record"' in tool, "要能把读数写进账本"
    assert '"found": summary["eligible_events"]' in tool, "账本行的 found 必须是样本量，不是事件总数"
    assert "算不了" in tool, "要明说有多少条算不了"
    assert "with_timestamps" in tool, "不可测的条数由它导出"


def test_the_sweep_records_latency_without_pretending_it_is_a_source():
    """`step` 包装会多记一行 found=0 的空行（实测出现过两行 latency），所以直接调用。"""
    script = (Path(__file__).resolve().parents[1] / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")

    assert "latency_report.py --db \"$DB\" --ledger \"$OUT\" --record" in script
    assert "step latency" not in script, "报告不是源"
