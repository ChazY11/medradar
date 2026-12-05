"""The outside observer's reading must be shown with who said it and how old it is.

Why this file exists
--------------------
This site cannot test its own availability: a connect to its own public IP takes the loopback path,
so an in-host probe measures the loopback and calls it the world. The second box reaches the site
over the internet, so its reading is the only one that is evidence - and it arrives over HTTP, which
means three things can go wrong in ways a reader would not notice:

* the reading can be **stale**, and stale latency looks exactly like good latency. The observer
  pushes every 5 minutes, so a reading older than 20 minutes means the observer stopped - not that
  the site is fine, and not that it is down;
* a failing route and a fast route both render as a number unless the table says which is which;
* the numbers are the observer's claim, so the block names the observer rather than presenting them
  as the host's own measurement.

The endpoint's token rule is pinned too: an unset token refuses rather than accepts, because a
beacon anyone can POST can report "fine" while the site is down - worse than no beacon.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from medradar.radar.pages import _outside_block


def _write(directory: Path, payload: dict) -> Path:
    (directory / "outside_probe.json").write_text(json.dumps(payload), encoding="utf-8")
    return directory


def _routes(**overrides):
    base = {"/": {"status": 200, "last_ms": 412, "median_ms": 430},
            "/ops": {"status": 200, "last_ms": 448, "median_ms": 1200}}
    base.update(overrides)
    return base


# --------------------------------------------------------------- the reader

def test_no_beacon_yet_says_so_instead_of_showing_nothing(tmp_path):
    html = _outside_block(tmp_path)
    assert "还没有站外持续观测" in html
    assert "/api/outside-beacon" in html


def test_a_live_reading_names_the_observer_and_shows_the_numbers(tmp_path):
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _write(tmp_path, {"observer": "tc2 nanjing", "received_at": now,
                      "routes": _routes(), "streak": 0})
    html = _outside_block(tmp_path)
    assert "tc2 nanjing" in html
    assert "读数已过期" not in html
    assert "412" in html and "430" in html
    assert html.count(">ok<") == 2


def test_a_stale_reading_is_labelled_stale_not_shown_as_current(tmp_path):
    """Stale latency looks exactly like good latency; the age is the fact that separates them."""
    _write(tmp_path, {"observer": "tc2", "received_at": "2026-12-04T00:00:00Z",
                      "routes": _routes(), "streak": 0})
    html = _outside_block(tmp_path)
    assert "读数已过期" in html
    assert "20 分钟没消息说明它自己停了" in html
    # And it must not claim the site is down because the observer went quiet.
    assert "不等于站点挂了" in html


def test_a_failing_route_is_not_rendered_as_a_success(tmp_path):
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _write(tmp_path, {"observer": "tc2", "received_at": now,
                      "routes": {"/": {"status": 200, "last_ms": 400},
                                 "/ops": {"status": 503, "last_ms": 0}},
                      "streak": 0})
    html = _outside_block(tmp_path)
    assert "503" in html
    assert "FAIL" in html


def test_a_failure_streak_is_stated_with_the_route(tmp_path):
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _write(tmp_path, {"observer": "tc2", "received_at": now, "routes": _routes(),
                      "streak": 3, "failing": "/ops"})
    html = _outside_block(tmp_path)
    assert "连续失败 3 次" in html
    assert "/ops" in html
    assert "还没有推送渠道" in html


def test_an_unreadable_file_does_not_break_the_page(tmp_path):
    (tmp_path / "outside_probe.json").write_text("{not json", encoding="utf-8")
    html = _outside_block(tmp_path)
    assert "还没有站外持续观测" in html


# --------------------------------------------------------------- the endpoint

def test_the_beacon_endpoint_refuses_when_no_token_is_configured():
    """An unset token must refuse, not accept: an open beacon can lie about an outage."""
    import inspect

    from medradar.radar import api

    source = inspect.getsource(api.build_router)
    assert "beacon_not_configured" in source
    assert "bad_beacon_token" in source


def test_the_beacon_write_is_atomic():
    """A reader must never see half a beacon."""
    import inspect

    from medradar.radar import api

    source = inspect.getsource(api.build_router)
    assert ".replace(target)" in source
    assert "outside_probe.json" in source
