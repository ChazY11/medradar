"""One malformed date in the **sample file** aborted the whole baseline run.

`RECALL_BASELINE_V0.json` is the one input a human edits: it is hand-compiled prose at grade C, and it is quoted
by the missed-detection baseline. `search()` opened with

    date = _moment(event["date"] + "T00:00:00Z")

so a single row whose `date` is not a date raised `ValueError: Invalid isoformat string` and **all** rows
produced nothing - the same failure shape already fixed for a ledger row's `event_at` ("one bad string must not
end a run"), but on the side of the ledger that a person types. Measured on a synthetic ledger 2026-12-20 with
two sample rows, one `date: "2024-02-15"` (a Masimo Rad-97 recall we do hold) and one `date: "15/02/2024"`:

    run()  ->  ValueError: Invalid isoformat string: '15/02/2024T00:00:00+00:00'   (no report at all)

The fix keeps the row, and keeps the denominator honest rather than convenient:

* `same_event` is `None` - **not judged**, which is neither 「同一件事」 nor 「另一件事」;
* the row **leaves the discovery-rate denominator** (`events_rated` says what the denominator is) and is counted
  as `sample_date_invalid` with its id printed, instead of sitting inside a rate as a silent `False`;
* it **stays** in `keyword_coverage`, because the corpus search never read the sample date - dropping it there
  would throw away a real statement about coverage;
* its `other_event` bin is untouched: `same_event is False`, not `not same_event`, so an un-rated row is not
  counted as a finding about another event.

The 8/10 and 1/10 of R20 are unchanged: the shipped sample has ten well-formed dates, so `events_rated == events`
and every number the report printed before it prints identically.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from tools.ops.recall_baseline import main, run

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""


def _ledger(tmp_path: Path, observations: list[tuple]) -> Path:
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", observations)
    connection.commit()
    connection.close()
    return db


def _baseline(tmp_path: Path, events: list[dict]) -> Path:
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


# Disclosed 2024-02-20, first observed 2024-02-25: a 5.0-day disclosure → discovery, inside ±90 of 2024-05-01
# (the sample date used by every other recall-baseline test) at 71 days.
_RAD97 = ("obs-1", "openfda_recall", "Masimo Rad-97 recall", "2024-02-25T00:00:00Z",
          "2024-02-15", "2024-02-20T00:00:00Z")

_GOOD = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
         "company_any": ["Masimo"], "product_any": ["Rad-97"], "what": "Masimo 血氧设备召回"}
_BAD = {"id": "medtronic-hawkone-2024", "date": "15/02/2024", "kind": "safety_event",
        "company_any": ["Medtronic"], "product_any": ["HawkOne"], "what": "Medtronic HawkOne 安全通告"}


def test_a_malformed_sample_date_no_longer_aborts_the_run(tmp_path: Path):
    """Before: `ValueError` and no report for any of the rows. After: a report, with the row accounted for."""
    report = run(str(_ledger(tmp_path, [_RAD97])), str(_baseline(tmp_path, [_GOOD, _BAD])))

    assert report["events"] == 2, "both sample rows are still in the file"
    assert report["sample_date_invalid"] == 1
    assert report["sample_date_invalid_ids"] == ["medtronic-hawkone-2024"]
    assert report["events_rated"] == 1, "the unusable row leaves the denominator, and the denominator says so"


def test_the_unusable_row_is_unjudged_not_another_event(tmp_path: Path):
    """`None` is neither 「同一件事」 nor 「另一件事」: a judging failure must not be binned as a finding."""
    ledger = _ledger(tmp_path, [_RAD97])
    report = run(str(ledger), str(_baseline(tmp_path, [
        {"id": "other", "date": "15/02/2024", "kind": "safety_event",
         "company_any": ["Masimo"], "product_any": ["Rad-97"], "what": "same words, broken date"}])))
    item = report["results"][0]

    assert item["found"] is True, "the corpus search does not read the sample date, so the hit is still a hit"
    assert item["world_date"] == "2024-02-15", "the row's own date is fine and is still reported"
    assert item["same_event"] is None, "not judged"
    assert item["sample_date_invalid"] is True
    assert report["other_event"] == 0, "an un-rated row is not counted as another event"
    assert report["world_date_unverified"] == 0, "nor as a row with no usable world date"
    assert report["discovery_rate"] is None, "no rated rows means no rate, not a 0.0%"


def test_the_rateable_row_still_carries_its_latency_and_the_rate(tmp_path: Path):
    """The good row must keep everything it had: same-event, discovery rate over the rated rows, latency."""
    report = run(str(_ledger(tmp_path, [_RAD97])), str(_baseline(tmp_path, [_GOOD, _BAD])))
    good = next(item for item in report["results"] if item["id"] == "masimo-rad97-2024")

    assert good["same_event"] is True
    assert good["world_date"] == "2024-02-15"
    assert good["latency_days"] == 5.0, "disclosure → discovery from the row's own published_at"
    assert good["latency_basis"] == "published_at→first_observed_at"
    assert report["discovery_rate"] == 1.0, "1 same event / 1 rated row — the broken row is not in the denominator"
    assert report["latency_median_days"] == 5.0
    assert report["latency_n"] == 1


def test_keyword_coverage_still_counts_the_unusable_row(tmp_path: Path):
    """Coverage is a statement about the corpus, and the corpus search never read the sample date."""
    report = run(str(_ledger(tmp_path, [_RAD97])), str(_baseline(tmp_path, [_GOOD, _BAD])))

    assert report["found"] == 1 and report["missed"] == 1, "the Medtronic row really is not in this ledger"
    assert report["keyword_coverage"] == 0.5, "1 of 2 sample rows — the broken date does not shrink this one"


def test_the_report_prints_the_denominator_and_names_the_row(tmp_path: Path, capsys):
    ledger = _ledger(tmp_path, [_RAD97])
    baseline = _baseline(tmp_path, [_GOOD, _BAD])

    assert main(["--db", str(ledger), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out

    assert "同事件发现 1/1 (100.0%)" in out, "the rate is over the rated rows, and the count shows it"
    assert "分母 1 = 2 条中剔除 1 条样本日期不可用" in out
    assert "样本日期不可用 1 条（medtronic-hawkone-2024）" in out, "the id is named, not just a count"
    assert "关键词覆盖 1/2 (50.0%)" in out, "coverage keeps the full denominator"
    # The note above quotes both verdicts to say it is neither; what must not happen is a **row** or a summary
    # count being labelled 「另一件事」 for a row that was never judged.
    assert "其中：另一件事" not in out, "no summary count of another event"
    assert "· 另一件事 ·" not in out, "and no row printed as another event"


def test_a_found_row_with_a_broken_sample_date_is_labelled_not_lost(tmp_path: Path, capsys):
    ledger = _ledger(tmp_path, [_RAD97])
    baseline = _baseline(tmp_path, [{"id": "masimo-broken-date", "date": "2024-13-45", "kind": "safety_event",
                                     "company_any": ["Masimo"], "product_any": ["Rad-97"], "what": "坏日期"}])

    assert main(["--db", str(ledger), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out

    assert "样本日期不可用 ·" in out or "· 样本日期不可用 ·" in out
    assert "世界日期 2024-02-15" in out, "the row's own date is still shown"
    assert "时延 未核" not in out and "时延      5.0 天" in out, "its latency is a fact about the row, not the sample"


def test_the_shipped_sample_is_unaffected(tmp_path: Path):
    """The shipped sample's ten dates all parse, so R20's 8/10 and 1/10 read exactly as before."""
    sample = Path(__file__).resolve().parents[1] / "docs" / "radar" / "RECALL_BASELINE_V0.json"
    baseline = json.loads(sample.read_text(encoding="utf-8"))
    report = run(str(_ledger(tmp_path, [_RAD97])), str(sample))

    assert report["events"] == len(baseline["events"]) == 10
    assert report["sample_date_invalid"] == 0, "a broken date in the shipped file would show up here"
    assert report["events_rated"] == report["events"]


def test_the_declaration_in_the_sample_file_names_this_rule():
    """Pinned against the real file: the declaration drifted from the code once already (same_event_days 90/540)."""
    from tools.ops.recall_baseline import _parse_or_none

    rule = json.loads((Path(__file__).resolve().parents[1] / "docs" / "radar"
                       / "RECALL_BASELINE_V0.json").read_text(encoding="utf-8"))["match_rule"]
    declared = rule["sample_date"]

    assert "分母" in declared and "events_rated" in declared, (
        "the declaration has to say the unusable row leaves the discovery-rate denominator")
    assert "关键词覆盖" in declared, "and that it stays in keyword coverage"
    assert _parse_or_none("15/02/2024") is None
    assert _parse_or_none("2024-02-15") is not None
