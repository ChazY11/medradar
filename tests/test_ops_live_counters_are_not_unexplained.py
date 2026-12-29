"""Round 73: /ops live counters (admission, reconciliation, latency) are recognised by sentence shape.

They are aggregates over radar.db and move whenever events/admission runs. Round 43 had registered the then-current
values; the next events run produced 13 new values and the census failed again. These tests use values that are NOT in
REGISTRY, proving the shape rules do the classification rather than a fixed allowed list.
"""
from __future__ import annotations

from tools.number_census import audit


def _unexplained(html: str) -> list[str]:
    report = audit([("/ops", html)])
    return [row["value"] for row in report["rows"] if row["kind"] == "unexplained"]


def test_admission_counters_are_explained_by_shape():
    html = ("<p>已判定 <b>98,765</b> 条观测（判定版本 radar-assessment-2026.11.21）："
            "进事件流（FEED） <b>43,210</b> · 进复核队列（REVIEW） <b>987</b> · 被挡（EXCLUDED） <b>45,678</b>。"
            "按档位：低相关（LOW_RELEVANCE） <b>41,111</b> · 高相关（HIGH_RELEVANCE） <b>5,555</b> · "
            "不相关（IRRELEVANT） <b>1,234</b> · 待复核（NEEDS_REVIEW） <b>987</b>。</p>"
            "<ul><li>no monitoring-technology signal —— <b>32,111</b> 条 no monitoring-technology signal in text</li></ul>")
    assert _unexplained(html) == []


def test_evidence_reconciliation_counters_are_explained_by_shape():
    html = "<p>安全事件 <b>1,999</b> 条 · 能对上底层观测 <b>1,777</b> 条 · 对不上 <b>222</b> 条（其中证据里没有编号 0 条）。</p>"
    assert _unexplained(html) == []


def test_latency_sample_and_median_counters_are_explained_by_shape():
    html = ("<p>实时发现（live）中位 1.65 小时 （p90 20.2h，<b>345</b> 条）· "
            "补课（backfill）中位 <b>1,234</b> 小时（<b>5,678</b> 条） · 12 条时钟不一致（负时延，不计入中位）。</p>"
            "<p>更早的旧记录（补课）中位 <b>234</b> 小时（<b>456</b> 条）。</p>")
    assert _unexplained(html) == []


def test_unrelated_plain_numbers_are_still_flagged():
    assert "987654" in _unexplained("<p>全新的数字 987,654 出现了</p>")
