from __future__ import annotations

import json
import sqlite3

from tools import backfill_daily_recall_cards as b


def test_backfill_fixes_treo_card_and_is_idempotent(tmp_path):
    db = tmp_path / "radar.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE observation (official_identifier TEXT, source TEXT, latest_version_id TEXT)")
    conn.execute("CREATE TABLE observation_version (version_id TEXT, payload TEXT)")
    payload = {"event_date_posted": "2026-12-04", "event_date_initiated": "2026-11-03",
               "cfres_id": "223818", "recalling_firm": "Bolton Medical Inc."}
    conn.execute("INSERT INTO observation VALUES (?,?,?)", ("Z-0611-2027", "openfda_recall", "v1"))
    conn.execute("INSERT INTO observation_version VALUES (?,?)", ("v1", json.dumps(payload)))
    conn.commit(); conn.close()
    daily = tmp_path / "2026-12-13.json"
    doc = {"items": [{
        "kind": "regulatory", "source": "FDA 召回",
        "url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRes/res.cfm?id=100260",
        "title": "FDA 召回：Bolton Medical Inc. — Generic Name: TREO",
        "summary": "TREO输送系统内毒素升高召回", "published_raw": "2026-12-12",
        "identifier": "recall:Z-0611-2027", "firm_initiated_at": "2026-11-03",
        "sources": [{"name": "FDA 召回", "url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRes/res.cfm?id=100260"}],
    }]}
    daily.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    records = b.load_recall_payloads(db)
    assert b.backfill_file(daily, records) == 1
    assert b.backfill_file(daily, records) == 0
    item = json.loads(daily.read_text(encoding="utf-8"))["items"][0]
    assert item["published_raw"] == "2026-12-04"
    assert item["url"].endswith("id=223818")
    assert item["sources"][0]["url"].endswith("id=223818")
    assert "厂商发起：2026-11-03" in item["summary"]
    assert (tmp_path / "2026-12-13.json.bak-atlas-backfill-recall").is_file()
