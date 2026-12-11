"""A sliding window loses filings; a watermark does not.

第 312 轮实测：40 家监测名单、最近 3 天只有 1 家有申报，扫描器连着 6 轮 `found=0`。
那 6 个 0 本身不假（有申报 ≠ 构成事件），但 `--since $(date -d '3 days ago')` 是**滑动**窗口：
某轮没跑（定时器停、部署重启、上游 429），那几天发布的 8-K 就永远在窗口之外，**且不留痕迹**。

水位规则：
* 第一次见某家公司 → 回看 30 天；
* 之后 → 从「上次见过的**最新申报日**」开始（重复一天不丢东西，扫描器自己幂等）；
* 该轮**失败就不动水位** → 下一轮窗口自动变宽，而不是把空档让过去；
* 水位过旧时最多回看 365 天，避免某天变成全量重扫。
"""

from __future__ import annotations

from datetime import date

from tools.ops.sec_watermark import (
    DEFAULT_LOOKBACK_DAYS,
    MAX_LOOKBACK_DAYS,
    advance,
    load_watermarks,
    save_watermarks,
    since_for,
)

TODAY = date(2026, 12, 12)


def test_first_scan_looks_back_the_default_window():
    assert since_for(885725, {}, today=TODAY) == (TODAY.replace(day=1)
                                                 .fromordinal(TODAY.toordinal() - DEFAULT_LOOKBACK_DAYS)).isoformat()


def test_a_known_watermark_starts_there():
    marks = {"885725": "2026-11-20"}
    assert since_for(885725, marks, today=TODAY) == "2026-11-20"


def test_the_window_cannot_go_back_more_than_a_year():
    marks = {"885725": "2020-01-01"}
    floor = date.fromordinal(TODAY.toordinal() - MAX_LOOKBACK_DAYS).isoformat()
    assert since_for(885725, marks, today=TODAY) == floor


def test_a_failed_round_does_not_advance_the_watermark():
    marks = {"885725": "2026-11-20"}
    assert advance(marks, 885725, None) == {"885725": "2026-11-20"}


def test_the_watermark_only_moves_forward():
    marks = {"885725": "2026-11-20"}
    advance(marks, 885725, "2026-12-01")
    assert marks["885725"] == "2026-12-01"
    advance(marks, 885725, "2026-11-25")   # 更旧的不许把水位拉回去
    assert marks["885725"] == "2026-12-01"


def test_watermarks_round_trip_and_survive_a_corrupt_file(tmp_path):
    path = tmp_path / "sec_watermarks.json"
    save_watermarks(path, {"885725": "2026-12-01"})
    assert load_watermarks(path) == {"885725": "2026-12-01"}
    path.write_text("{not json", encoding="utf-8")
    assert load_watermarks(path) == {}
