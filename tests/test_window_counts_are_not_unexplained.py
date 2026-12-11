"""A window count is not an unexplained number.

Measured 2026-12-11 (round 302): `/ops` prints

    研究队列 · DONE 402 · 700 份 · 近 6 小时 298 份（49.67 份/小时）

and the census reported `298` as a brand-new unexplained number. It is not unexplained: it is
a **live count over a window**, and by construction it changes every time the research loop
runs. No baseline can hold it, so accepting it with `--update-baseline` would fail again
within the hour.

The distinction the census needs is 「它陈述的是窗口内的量」 vs 「它对世界做了断言」.
A number immediately after a time-window phrase (近 N 小时 / 近 N 天 / N 份每小时) is the
former. The rules match that **shape**, never the magnitude - a real count that happens to be
298 must still be caught.
"""

from __future__ import annotations

from tools.number_census import audit


def _unexplained(html: str) -> list[str]:
    report = audit([("/ops", html)])
    return [row["value"] for row in report["rows"] if row["kind"] == "unexplained"]


def test_a_window_count_is_explained():
    html = "<p>研究队列 · 近 6 小时 298 份（49.67 份/小时）</p>"
    assert _unexplained(html) == []


def test_a_day_window_count_is_explained():
    html = "<p>近 3 天 1,204 份</p>"
    assert _unexplained(html) == []


def test_a_plain_count_is_still_unexplained():
    """The other half: the rule must not swallow ordinary numbers."""
    html = "<p>研究队列 · DONE 402 · 700 份</p>"
    assert "402" in _unexplained(html) or "700" in _unexplained(html)


def test_the_same_value_outside_a_window_is_still_flagged():
    """298 is only explained *because of where it sits*. Same digits, no window phrase."""
    assert _unexplained("<p>这一级共 298 条</p>") != []
