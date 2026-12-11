"""R48: the same fact, learned twice - and the second time it would have produced a false all-clear.

R47's quiet-proof was "the scan row is recent and reports `found=0`". Measured 2026-12-11 on the live log: for the
`news` and `rss_media` steps `found` is **always 0** - the real counts sit in the note (`new=`, `upd=`). So that rule
would have marked every news feed quiet, turning a genuine three-feed staleness into a green board.

Two more pieces of evidence were also unusable as proof: a row whose note says `skipped by cadence` (the scheduler
deliberately did not run this round) and a row that reports `found=3, stored=0` (we saw things and kept none - the
problem is on our side).

The mapping was also missing: `news_mpo` has no row of its own; it rides the `news` step. R44 learned exactly this
for `openfda_recall` and wrote it inside `cadence_audit`; two rounds later the same fact was needed again and was not
there. It now lives in one place, `medradar/intelligence/events/steps.py`, and both tools import it - a fact copied
into a second tool is a fact the second tool will get wrong.

So quiet now requires **all three counters zero**, a recent `ok` row, and no cadence skip. Anything less is "no
evidence", which keeps the verdict at STALE-HEAD. The tests below pin each of those four ways to be wrong.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import json

from medradar.intelligence.events.steps import STEP_OF_SOURCE, step_for
from tools.ops.verification_coverage import coverage

NOW = datetime.now(timezone.utc)


def _db(path: Path, *, source: str, hours_ago: float) -> str:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, source_published_at TEXT,"
                       " event_date TEXT, first_detected_at TEXT, last_verified_at TEXT)")
    stamp = (NOW - timedelta(hours=hours_ago)).isoformat()
    connection.execute("INSERT INTO intel_event VALUES ('e1', ?, '2026-12-01', '2026-12-01', ?, ?)",
                       (source, stamp, stamp))
    connection.commit()
    connection.close()
    return str(path)


def _scan(path: Path, rows: list[dict]) -> str:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return str(path)


def _verdict(tmp_path: Path, source: str, scan_rows: list[dict]) -> str:
    db = _db(tmp_path / "r.db", source=source, hours_ago=60)
    scan = _scan(tmp_path / "scan.jsonl", scan_rows)
    report = coverage(db, events_scan=scan)
    return next(item for item in report["rows"] if item["source"] == source)["verdict"]


def _row(label: str, *, hours: float = 1, ok: bool = True, found: int = 0, stored: int = 0,
         updated: int = 0, note: str = "") -> dict:
    return {"at": (NOW - timedelta(hours=hours)).isoformat(), "source": label, "ok": ok,
            "found": found, "stored": stored, "updated": updated, "note": note}


def test_a_sub_source_rides_its_step_label(tmp_path: Path):
    """A leads-lane source has no row of its own; the 
ews step is the only evidence that exists."""
    assert step_for("news_medtechdive") == "news"
    verdict = _verdict(tmp_path, "news_medtechdive", [_row("news")])
    assert verdict == "QUIET-UPSTREAM"


def test_a_dead_found_field_does_not_hide_real_output(tmp_path: Path):
    """`news` reports found=0 forever; stored=4 means it kept four items, so the head should not be stale."""
    row = _row("news", found=0, stored=4, updated=4, note="found=0 new=4 upd=4")
    assert _verdict(tmp_path, "news_mpo", [row]) == "STALE-HEAD"


def test_a_skipped_round_is_not_proof_of_watching(tmp_path: Path):
    row = _row("news", note="skipped by cadence:   news_mdo：第 58 轮，每 12 轮")
    assert _verdict(tmp_path, "news_mpo", [row]) == "STALE-HEAD"


def test_seeing_things_and_keeping_none_is_not_quiet(tmp_path: Path):
    assert _verdict(tmp_path, "sec_edgar", [_row("sec_edgar", found=3)]) == "STALE-HEAD"


def test_a_failed_scan_is_not_proof(tmp_path: Path):
    assert _verdict(tmp_path, "sec_edgar", [_row("sec_edgar", ok=False)]) == "STALE-HEAD"


def test_the_shared_map_is_the_only_copy():
    """A second copy in a tool is how the second tool gets it wrong."""
    from tools.ops import cadence_audit

    assert cadence_audit.UMBRELLA is STEP_OF_SOURCE
