"""The offline event/observation pairing CLI must report the same truth as `/ops`.

Regression origin (2026-12-30): production `/ops` used exact per-source IDs plus
URL fallback and showed 1,096 paired / 199 unpaired, while
`tools/ops/event_observation_pairing.py` used its own `LIKE '%key%'` lookup with
no URL fallback and reported 978 / 317.  The fixtures below cover the three
ways a private second implementation drifts: false substring hits, opaque
observation IDs that only a URL can join, and truncation of the URL pool.
"""
from __future__ import annotations

import json
import re
import sqlite3

from medradar.radar.pages import _backing_block
from tools.ops.event_observation_pairing import pairing


def _fixture(tmp_path):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.executescript(
        """
        CREATE TABLE observation (
            source_record_id TEXT,
            source_url TEXT,
            source TEXT
        );
        CREATE TABLE intel_event (
            event_id TEXT,
            event_type TEXT,
            evidence_json TEXT,
            title TEXT,
            source_id TEXT
        );
        """
    )
    observations = [
        ("recall:Z-0637-2027", "https://api.fda.gov/device/recall.json?search=Z-0637-2027", "openfda_recall"),
        # Decoy contains the key only as a substring; exact per-source IDs must not join it.
        ("prefix:510k:K250854:suffix", "https://example.test/decoy/510k", "openfda_device"),
        ("mdr:50086458", "https://api.fda.gov/device/event.json?search=mdr_report_key:50086458", "openfda_maude"),
        # Observation uses an opaque internal ID; only the URL base can join it.
        ("41397028", "https://www.gov.uk/drug-device-alerts/example-alert#section", "mhra_alerts"),
        ("opaque-77", "https://example.test/notice/opaque", "mystery_feed"),
        ("bfarm:54286-26", "https://www.bfarm.de/SharedDocs/Kundeninfos/DE/09/2026/54286-26_kundeninfo_de.html", "bfarm_fsn"),
        # A second substring trap in the MAUDE lane.  It contributes to lane_rows
        # but must not count as a paired observation for mdr report 50086459.
        ("mdr:50086459-extra", "https://example.test/other-report", "openfda_maude"),
    ]
    events = [
        ("ev-recall", '[{"url": "https://api.fda.gov/device/recall.json?search=product_res_number:Z-0637-2027"}]', "", "openfda_recall"),
        ("ev-recall-decoy", '[{"url": "https://api.fda.gov/device/510k.json?search=k_number:K250854"}]', "", "openfda_510k"),
        ("ev-maude", '[{"url": "https://api.fda.gov/device/event.json?search=mdr_report_key:50086458"}]', "", "openfda_maude"),
        ("ev-mhra", '[{"url": "https://www.gov.uk/drug-device-alerts/example-alert"}]', "MHRA alert", "mhra_alerts"),
        ("ev-unkeyed", '[{"url": "https://example.test/notice/opaque#top"}]', "Opaque notice", "mystery_feed"),
        ("ev-both", '[{"url": "https://www.bfarm.de/SharedDocs/Kundeninfos/DE/09/2026/54286-26_kundeninfo_de.html"}]', "", "bfarm_fsn"),
        ("ev-maude-unpaired", '[{"url": "https://example.test/uncollected-maude"}]', "mdr_report_key:50086459", "openfda_maude"),
    ]
    con.executemany("INSERT INTO observation VALUES (?,?,?)", observations)
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)",
                    [(event_id, "safety_event", evidence, title, source)
                     for event_id, evidence, title, source in events])
    con.commit()
    return db, con


def _page_counts(html: str) -> tuple[int, int, int, int]:
    match = re.search(
        r"安全事件 <b>(\d+)</b> 条 · 能对上底层观测 <b>(\d+)</b> 条 · "
        r"对不上 (\d+) 条（其中证据里没有编号 (\d+) 条）", html, re.S)
    assert match, html[:500]
    return tuple(int(group) for group in match.groups())


def test_offline_pairing_uses_exact_ids_url_fallback_and_matches_the_page(tmp_path):
    db, con = _fixture(tmp_path)
    try:
        result = pairing(str(db))
        html = _backing_block(tmp_path)
    finally:
        con.close()

    # The page and the offline tool must agree on all four displayed counts.
    assert _page_counts(html) == (result["events"], result["paired_total"], result["unpaired_total"], result["unpaired_unkeyed"])
    assert (result["events"], result["paired_total"], result["unpaired_total"], result["unpaired_unkeyed"]) == (7, 5, 2, 0)
    assert result["paired"] == {
        "openfda_recall": 1, "openfda_maude": 1, "mhra_alerts": 1,
        "mystery_feed": 1, "bfarm_fsn": 1,
    }
    assert result["unpaired"] == {"openfda_510k": 1, "openfda_maude": 1}
    assert result["paired_by_method"] == {"id_only": 2, "url_only": 2, "both": 1}
    assert result["keyed_events"] == 6 and result["unkeyed_events"] == 1
    assert result["lane_rows"] == {"openfda_device": 1, "openfda_maude": 2}

    # The unkeyed event was joined by URL, so it is paired rather than reported
    # as an unpaired "(no key)" event.  The two decoys stayed unpaired.
    assert "mystery_feed" in result["paired"] and "mystery_feed" not in result["unpaired"]
    assert "(no key)" not in result["paired"] and "(no key)" not in result["unpaired"]


def test_offline_pairing_searches_every_url_base_in_bounded_batches(tmp_path):
    """More than 128 opaque-ID records must all pair by URL, as on `/ops`."""
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.executescript(
        """
        CREATE TABLE observation (source_record_id TEXT, source_url TEXT, source TEXT);
        CREATE TABLE intel_event (event_id TEXT, event_type TEXT, evidence_json TEXT, title TEXT, source_id TEXT);
        """
    )
    observations = []
    events = []
    for index in range(205):
        url = f"https://example.test/notices/n{index:03d}"
        evidence = json.dumps([{"url": url + f"#anchor-{index}"}])
        observations.append((f"opaque-{index}", url + f"#obs-{index}", "mystery_feed"))
        events.append((f"ev-{index}", "safety_event", evidence, "Opaque notice", "mystery_feed"))
    con.executemany("INSERT INTO observation VALUES (?,?,?)", observations)
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", events)
    con.commit()
    try:
        result = pairing(str(db))
        html = _backing_block(tmp_path)
    finally:
        con.close()

    assert _page_counts(html) == (205, 205, 0, 0)
    assert (result["events"], result["paired_total"], result["unpaired_total"]) == (205, 205, 0)
    assert result["paired"] == {"mystery_feed": 205}
    assert result["paired_by_method"] == {"id_only": 0, "url_only": 205, "both": 0}
