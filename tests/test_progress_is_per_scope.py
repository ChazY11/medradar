"""R114: the source was 「healthy」 because a scope that ingests nothing kept refreshing the shared timestamp.

R113 corrected the label to `checked-but-empty`. This round asks *why* it is empty, and the answer is in `sync_checkpoint`,
which records progress **per scope**:

```
openfda_recall · cadence 2.0h · last_checked 2026-12-11T23:20:19 · watermark 2026-12-07
    code:BZK   最后 2026-12-05T21:50:37（146.9h 前）· 3 条
    code:CCK   最后 2026-12-05T21:50:42（146.9h 前）· 84 条
    window     最后 2026-12-08T21:55:04（74.9h 前）· 232 条
    → 真正取数的 window scope 最后一次是 74.9h 前

pubmed · cadence 6.0h · last_checked 2026-12-11T20:26:51
    query:cardio 最后 2026-12-11T20:26:40（4.3h 前）· 4 条 …（每个 scope 都新）
```

Meanwhile openFDA reports **36 device recalls posted since 2026-12-07**. So the data exists, the window scope stopped, and
`source_state`'s single `last_checked_at` stayed fresh — which is why the scheduler prints「is not due yet」every cycle.

**One field was serving two purposes**: 「这个来源被碰过」 and 「这个来源取到数了」. A per-scope view separates them.
"""
from __future__ import annotations

import sqlite3

from tools.ops.source_scope_progress import scopes


def _db(tmp_path):
    connection = sqlite3.connect(tmp_path / "radar.db")
    connection.executescript(
        "CREATE TABLE sync_checkpoint (source TEXT, run_id TEXT, scope_id TEXT, cursor TEXT,"
        " records_seen INTEGER, saved_at TEXT);")
    rows = [("openfda_recall", "r1", "window", None, 232, "2026-12-08T21:55:04+00:00"),
            ("openfda_recall", "r2", "code:CCK", None, 84, "2026-12-05T21:50:42+00:00"),
            ("openfda_recall", "r3", "window", None, 200, "2026-12-07T21:54:58+00:00")]
    connection.executemany("INSERT INTO sync_checkpoint VALUES (?,?,?,?,?,?)", rows)
    connection.commit()
    connection.close()
    return tmp_path / "radar.db"


def test_progress_is_reported_per_scope_not_per_source(tmp_path):
    radar = str(_db(tmp_path))
    rows = scopes(radar, "openfda_recall")
    by_scope = {row["scope"]: row for row in rows}
    assert set(by_scope) == {"window", "code:CCK"}
    assert by_scope["window"]["last_saved"] == "2026-12-08T21:55:04"
    assert by_scope["code:CCK"]["last_saved"] == "2026-12-05T21:50:42"


def test_the_newest_checkpoint_of_each_scope_is_the_one_reported(tmp_path):
    """Two window checkpoints exist; the newer one must win, or the age would overstate the gap."""
    radar = str(_db(tmp_path))
    window = [row for row in scopes(radar, "openfda_recall") if row["scope"] == "window"][0]
    assert window["records_seen"] == 232


def test_a_source_with_no_checkpoints_reports_nothing_rather_than_zero(tmp_path):
    radar = str(_db(tmp_path))
    assert scopes(radar, "never_ran") == []
