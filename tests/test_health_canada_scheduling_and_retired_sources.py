from __future__ import annotations

from pathlib import Path

from medradar.radar.classify import RuleMapper
from medradar.radar.health import HEALTHY, system_status
from medradar.radar.ledger import ObservationLedger, utc_now_iso
from medradar.radar.records import MAPPING_VERSION, RawRecord
from medradar.radar.taxonomy import load_taxonomy

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config" / "radar"


def _healthy_ledger(tmp_path: Path) -> ObservationLedger:
    ledger = ObservationLedger(tmp_path / "radar.db")
    ledger.ensure_source("openfda_device", label="FDA", adapter_version="a1", cadence_hours=24)
    ledger.note_source_success("openfda_device", run_id="run", observed_update=True)
    record = RawRecord(
        source="openfda_device", source_record_id="rec-1", official_identifier="rec-1",
        record_type="regulatory_record", title="Bedside monitor",
        url="https://example.test/rec-1", published_at="2026-11-10",
        published_at_precision="date", payload={"title": "Bedside monitor"},
        text="bedside monitor", extra={"official_identifier": "rec-1"},
    )
    ledger.record_observation(
        record, RuleMapper(load_taxonomy(str(CONFIG_DIR))).map(record), run_id="r1",
        adapter_version="a1", mapping_version=MAPPING_VERSION,
    )
    ledger.set_runtime("last_cycle", {"finished_at": utc_now_iso(), "status": "OK"})
    return ledger


def _stale(ledger: ObservationLedger, source_id: str) -> None:
    ledger.ensure_source(source_id, label=source_id, adapter_version="a1", cadence_hours=3)
    ledger.note_source_success(source_id, run_id="old", observed_update=True)
    ledger.con.execute(
        "UPDATE source_state SET last_checked_at='2026-12-01T00:00:00+00:00',"
        " last_success_check_at='2026-12-01T00:00:00+00:00' WHERE source_id=?", (source_id,))
    ledger.con.commit()


def test_retired_source_is_not_a_monitored_staleness_failure(tmp_path: Path):
    ledger = _healthy_ledger(tmp_path)
    _stale(ledger, "news_medcity")  # retired: not a device source, see expected RETIRED_SOURCES
    _stale(ledger, "health_canada")  # real source, still must be reported when stale
    payload = system_status(ledger, None, load_taxonomy(str(CONFIG_DIR)))
    check = next(c for c in payload["verdict"]["checks"] if c["id"] == "critical_sources")
    sources = {row["source_id"] for row in check["observed"]["sources"]}
    assert "news_medcity" not in sources
    assert "health_canada" in sources
    ledger.close()


def test_retired_source_alone_leaves_the_healthy_ledger_healthy(tmp_path: Path):
    ledger = _healthy_ledger(tmp_path)
    _stale(ledger, "news_medcity")
    payload = system_status(ledger, None, load_taxonomy(str(CONFIG_DIR)))
    assert payload["state"] == HEALTHY, payload["verdict"]["reasons"]
    ledger.close()


def test_health_canada_is_wired_into_the_events_chain():
    text = (ROOT / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")
    line = next((ln.strip() for ln in text.splitlines() if ln.strip().startswith("step health_canada")), "")
    assert "tools/ops/scan_health_canada.py" in line
    assert "--store \"$DB\"" in line
