"""R33: a lagging source must say so by itself - and the reader must not lie in three specific ways.

R32 found `openfda_maude` 18 days behind its own publisher with a tool that only runs when a person remembers.
The tool becomes a timer, and `/ops` reads the file it writes. That split is deliberate: the page must not make
four outbound HTTP calls while rendering, and a network probe must not be able to slow a page down or turn its
own failure into a 500.

Each test below is one way this block could tell an operator something false:

* a **missing** file reported as "0 behind" - the probe never ran, which is not the same as good news;
* a **stale** file presented as today's verdict - six-hour cadence, so a two-day-old file means the timer is dead
  and that is the thing to say;
* a **BEHIND** source buried in a table - the whole point is that it is visible without being asked about.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.upstream import STALE_AFTER_HOURS, block, read


def _write(path: Path, *, age_hours: float = 1.0, rows: list[dict] | None = None) -> Path:
    payload = {
        # the writer stamps UTC with an offset (R34); a naive stamp is an older file and gets clamped
        "checked_at": (datetime.now(timezone.utc) - timedelta(hours=age_hours)).isoformat(timespec="seconds"),
        "rows": rows if rows is not None else [
            {"source": "openfda_510k", "upstream_newest": "2026-11-29", "ledger_newest": "2026-11-29",
             "upstream_ahead_days": 0, "verdict": "SAME", "error": ""},
            {"source": "openfda_maude", "upstream_newest": "2026-10-30", "ledger_newest": "2026-10-30",
             "upstream_ahead_days": 0, "verdict": "SAME", "error": ""},
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def test_a_missing_file_says_the_probe_never_ran(tmp_path: Path):
    data = read(tmp_path / "upstream_lag.json")
    assert data["available"] is False
    rendered = block(tmp_path / "upstream_lag.json")
    assert "还没跑过" in rendered
    assert "0 落后" not in rendered and "没有落后" not in rendered


def test_a_fresh_parity_report_prints_parity(tmp_path: Path):
    path = _write(tmp_path / "upstream_lag.json", age_hours=1.5)
    data = read(path)
    assert data["available"] and not data["stale"]
    rendered = block(path)
    assert "没有落后的源" in rendered
    assert "1.5 小时前探测" in rendered


def test_a_stale_file_says_the_probe_stopped(tmp_path: Path):
    path = _write(tmp_path / "upstream_lag.json", age_hours=STALE_AFTER_HOURS + 6)
    assert read(path)["stale"] is True
    rendered = block(path)
    assert "探测已过期" in rendered
    # It must not print last week's verdict as if it were today's.
    assert "没有落后的源" not in rendered.split("探测已过期")[-1].replace("。", "")


def test_a_behind_source_is_the_first_thing_on_the_line(tmp_path: Path):
    path = _write(tmp_path / "upstream_lag.json", rows=[
        {"source": "openfda_510k", "upstream_newest": "2026-11-29", "ledger_newest": "2026-11-29",
         "upstream_ahead_days": 0, "verdict": "SAME", "error": ""},
        {"source": "openfda_maude", "upstream_newest": "2026-10-30", "ledger_newest": "2026-10-12",
         "upstream_ahead_days": 18, "verdict": "BEHIND", "error": ""},
    ])
    rendered = block(path)
    head = rendered.split("<div class=\"small muted\">")[0]
    assert "openfda_maude 落后于上游" in head
    assert "差 18 天" in rendered


def test_an_unreachable_source_is_named_not_hidden(tmp_path: Path):
    path = _write(tmp_path / "upstream_lag.json", rows=[
        {"source": "openfda_maude", "upstream_newest": None, "ledger_newest": "2026-10-12",
         "upstream_ahead_days": None, "verdict": "UNKNOWN", "error": "HTTPError: 500"},
    ])
    rendered = block(path)
    assert "openfda_maude" in rendered and "UNKNOWN" in rendered
    assert "1 个源这次没问出来" in rendered


def test_a_corrupt_file_does_not_raise(tmp_path: Path):
    path = tmp_path / "upstream_lag.json"
    path.write_text("{not json", encoding="utf-8")
    data = read(path)
    assert data["available"] is False
    assert "文件读不出来" in block(path)


def test_radar_paths_exposes_the_directory_the_probe_writes_to():
    """The first wiring used `service.paths.radar`, which does not exist.

    The guard swallowed the AttributeError and the card silently never appeared - and a metric that fails to
    render looks exactly like a metric with no news. The probe file lives in `paths.root`.
    """
    from medradar.radar.paths import RadarPaths

    paths = RadarPaths(Path("/tmp/radar"))
    assert not hasattr(paths, "radar"), "if this attribute ever appears, the wiring comment is stale"
    assert paths.root.name == "radar"
    assert (paths.root / "upstream_lag.json").name == "upstream_lag.json"


def test_a_utc_stamp_with_an_offset_does_not_raise(tmp_path: Path):
    """Measured 2026-12-11: once the writer stamped +00:00, datetime.now() minus an aware stamp raised
    TypeError, the ops guard swallowed it, and the card silently disappeared for one deploy - a metric that fails
    to render looks exactly like a metric with no news."""
    from datetime import datetime, timezone, timedelta

    path = tmp_path / "upstream_lag.json"
    path.write_text(json.dumps({
        "checked_at": (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat(timespec="seconds"),
        "rows": [{"source": "openfda_510k", "upstream_newest": "2026-11-29",
                    "ledger_newest": "2026-11-29", "upstream_ahead_days": 0, "verdict": "SAME"}],
    }), encoding="utf-8")
    data = read(path)
    assert data["available"] is True
    assert data["age_hours"] == 0.5
    assert "没有落后的源" in block(path)
