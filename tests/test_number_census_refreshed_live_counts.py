"""Round 223: refreshed live readings on /sources, /preprints and /ops keep their provenance.

After the 2026-12-31 nightly refresh the census ratchet reported 15 new unexplained numbers
(6 sources, 2 preprints, 7 ops). They were moving readings of already-described quantities:
patent gaps and night estimates, bodyless status counts, Google Patents coverage, TTL-unseen
queue and tail, ops row counts, latency measurements and the previous selfcheck failure text.
The shapes below classify those sentences; an arbitrary new claim must still be flagged.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _unexplained(name: str, html: str) -> set[str]:
    from tools.number_census import audit

    report = audit([(name, "<p>" + html + "</p>")])
    return {item["value"] for item in report["findings"]}


@pytest.mark.parametrize(("name", "html", "values"), [
    ("sources", "专利还差 1,870 条申请人记录、 229 个受让人", {"1870", "229"}),
    ("sources", "其余保持原状态：被限流（rate_limited_block） 413 · 抓取失败（failed） 86 · 空记录（empty_record） 66。", {"413", "86", "66"}),
    ("sources", "专利 1,161 Google Patents 分批抓取，覆盖有限", {"1161"}),
    ("sources", "夜间预算每晚 3 家，就是 150 晚", {"150"}),
    ("sources", "按这个速率缺口要 1,870 次尝试 （约 624 晚）", {"624", "1870"}),
    ("preprints", "145 条还没有查过。", {"145"}),
    ("preprints", "没有摘要、也没有「源方没有」标记的有 145 条，其中 40 条会尝试（上限 40）", {"145", "40"}),
    ("preprints", "另有 135 条没列出", {"135"}),
    ("ops", "bulk_patent_assignee 3,117 1,130 受让人行 / 其中真正的申请人记录", {"3117"}),
    ("ops", "clinical question; monitoring technology is not under study —— 6,245 条 被挡不等于不存在", {"6245"}),
    ("ops", "/device · 00724995089511 · 规格条目：页面 210 · 库 221", {"00724995089511", "221"}),
    ("ops", "/sources 200 &lt; 3509 ms 3509 ms ok", {"3509"}),
    ("ops", "精确时间戳 266/277（96.03%） · 仅日期 21 条", {"266", "21"}),
    ("ops", "L3 研究队列 · CANCELLED 30, DONE 3433 · 73515 份", {"30", "3433"}),
    ("sources", "专利线： 1,161 件专利 · 1,130 条申请人记录", {"1161"}),
    ("sources", "补齐记录要再检索约 448 家，补齐受让人要再检索约 229 家", {"229"}),
    ("sources", "全量历史，远超 1,870 条缺口", {"1870"}),
    ("preprints", "这些状态是什么意思 × 413 —— 被限流拒绝（403/429）", {"413"}),
])
def test_refreshed_live_readings_are_classified_by_their_sentence(name, html, values):
    missing = values & _unexplained(name, html)
    assert not missing, (name, missing)


def test_an_arbitrary_new_claim_is_still_unexplained():
    found = _unexplained("ops", "新发现 777 条损坏的植入记录，原因尚不明确。")
    assert "777" in found
