"""页面上的源状态要说清「该等」还是「该查」。

第 284 轮实测：`europepmc` 的 24 次失败原文是 `TransientHttpError: 503`（上游关门），
而页面与自检都把它写成「这个源坏了」——读者会去读采集器，而那时该做的是等上游。
"""

from __future__ import annotations

from medradar.radar.pages import _failure_kind_text
from medradar.radar.source_health import FAILURE_KIND_LABEL, classify_failure


def test_an_upstream_503_reads_as_wait_not_investigate():
    assert classify_failure("TransientHttpError: 503")[0] == "upstream"
    text = _failure_kind_text({"failure_kind": "upstream"})
    assert "等它" in text and "采集器" in text


def test_a_blocked_source_says_change_the_lane():
    text = _failure_kind_text({"failure_kind": "blocked"})
    assert "拒绝" in text


def test_unknown_shows_nothing_rather_than_a_wrong_label():
    assert _failure_kind_text({}) == ""
    assert _failure_kind_text({"failure_kind": "unknown"}) == ""


def test_every_kind_has_a_label():
    for kind in ("upstream", "blocked", "ours"):
        assert FAILURE_KIND_LABEL[kind].strip(), kind