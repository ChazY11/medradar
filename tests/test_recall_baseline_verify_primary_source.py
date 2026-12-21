"""The missed-detection sample is grade C; this is the instrument that puts its **dates** against a primary source.

`docs/radar/RECALL_BASELINE_V0.json` says of itself that the rows were compiled from public knowledge and that
**no primary announcement was checked per row**. That is fine for the question the sample was built to ask
(「我们库里有没有它」), and not fine for the date, because `recall_baseline.py` decides「是不是同一件事」 by
comparing that hand-typed date with the corpus world date at ±90 days. A row dated ten months off does not
produce 「我们漏了」; it produces 「我们判错了」 - the tool's input problem printed as a coverage conclusion.

`tools/ops/recall_baseline_verify.py` takes each row's declared openFDA query to the primary source and writes
`docs/radar/RECALL_BASELINE_V0_VERIFICATION.json`. Five things in that artifact are load-bearing, and each fails
silently without a test:

1. **The verdicts stay five different sentences.** `not_found` means the query hit 0 records; `error` means we
   did not get an answer this time. Reading an outage as 「来源里没有」 is the exact mistake
   `docs/DATA_STRATEGY.md` §2d records for `event_date` (a 404 that looked like 「没有召回」). openFDA answers
   **404 for both**「no matches」and a misspelled field name, so a 404 is kept as `not_found` **with the query
   string printed** - a wrong field name is then visible and fixable.
2. **The artifact has to be about the sample that is on disk now.** The sha256 of the sample is recorded; a
   sample edited without re-running the tool leaves an artifact that answers a question about the **old** file.
   The test says so in words rather than letting the old verdicts read as current.
3. **A matching date is not a matching device.** Measured 2026-12-21: `masimo-rad97-2024` matched a 2024-04-12
   Masimo recall whose product is **Rad-G**; of the sample's product words only the generic `pulse oximeter` was
   in the witness text. The date verdict is about the date - `product_words_matched` and the witness text are
   printed next to it so that this is visible without anyone re-fetching the record.
4. **Query strings carry no dates.** A query with a date range in it asks the source for the answer and then
   checks the answer, which erases exactly the drift the tool exists to find.
5. **`same_event_days` is the same number the coverage tool uses.** If the two drift apart, a row is
   「confirmed」 here and 「another event」 there, and neither output looks wrong on its own.
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.error
from pathlib import Path

from tools.ops import recall_baseline
from tools.ops import recall_baseline_verify as verify

_ROOT = Path(__file__).resolve().parents[1]
_SAMPLE_FILE = _ROOT / "docs" / "radar" / "RECALL_BASELINE_V0.json"
_ARTIFACT_FILE = _ROOT / "docs" / "radar" / "RECALL_BASELINE_V0_VERIFICATION.json"

_VERDICTS = {"confirmed", "drifted", "not_found", "unverifiable", "error"}

#: One real openFDA device recall record, as retrieved 2026-12-20: HeartMate 3, recalling firm **Thoratec**, which
#: is why the sample row queries the product name rather than `recalling_firm:Abbott`. Two date fields, 21 days
#: apart - the reason `_candidates` emits one candidate per date field instead of picking one.
_HEARTMATE = {
    "res_event_number": "94232",
    "recalling_firm": "Thoratec Corp.",
    "product_description": "Thoratec HeartMate 3, LVAS Implant Kit, REF:106524US, Sterile EO, RxOnly",
    "event_date_initiated": "2024-03-01",
    "event_date_posted": "2024-03-22",
}


def _no_network(records, error=None):
    """A `fetch` stub that records how it was called, so the endpoint and query can be asserted."""
    calls: list[tuple] = []

    def fetch(endpoint, query, **kwargs):
        calls.append((endpoint, query, kwargs))
        return records, error

    fetch.calls = calls  # type: ignore[attr-defined]
    return fetch


def _row(**overrides) -> dict:
    row = {
        "id": "abbott-heartmate3-2024",
        "kind": "safety_event",
        "date": "2024-03-01",
        "company_any": ["Abbott"],
        "product_any": ["HeartMate", "Left ventricular assist"],
        "verify": {"source": "openfda_device_recall", "query": 'product_description:"HeartMate"'},
    }
    row.update(overrides)
    return row


# --- verdicts are five different sentences ---------------------------------------------------------------


def test_a_record_within_the_tolerance_is_confirmed_and_names_the_witness():
    fetch = _no_network([_HEARTMATE])
    row = verify.verify_event(_row(), fetch)

    assert row["verdict"] == "confirmed"
    assert row["drift_days"] == 0
    assert row["witness"]["record_id"] == "94232"
    # Both date fields were candidates; the nearer one won and the witness says which.
    assert row["witness"]["field"] == "event_date_initiated"
    assert row["witness"]["date"] == "2024-03-01"
    assert "HeartMate 3" in row["witness"]["text"]
    assert row["records"] == 1
    assert fetch.calls == [("recall", 'product_description:"HeartMate"', {"limit": verify.DEFAULT_LIMIT,
                                                                        "timeout": verify.DEFAULT_TIMEOUT})]


def test_every_date_field_of_a_record_is_a_candidate_not_just_the_first():
    candidates = verify._candidates([_HEARTMATE], verify.SOURCES["openfda_device_recall"])

    assert sorted(c["field"] for c in candidates) == ["event_date_initiated", "event_date_posted"]
    posted = next(c for c in candidates if c["field"] == "event_date_posted")
    assert posted["date"] == "2024-03-22"


def test_a_record_outside_the_tolerance_is_drifted_with_the_signed_gap():
    # The real HawkOne row: the sample says 2024-09-01, the nearest primary record is 2022-01-19.
    hawkone = {"res_event_number": "89229", "recalling_firm": "ev3 Inc.",
               "product_description": "Medtronic HawkOne Directional Atherectomy System",
               "event_date_posted": "2022-01-19", "event_date_initiated": "2022-01-14"}
    fetch = _no_network([hawkone])
    row = verify.verify_event(
        _row(id="medtronic-hawkone-2024", date="2024-09-01", product_any=["HawkOne", "atherectomy"],
             verify={"source": "openfda_device_recall", "query": 'product_description:"HawkOne"'}),
        fetch)

    assert row["verdict"] == "drifted"
    assert row["drift_days"] == -956
    assert "容差" in row["reason"]
    assert row["witness"]["record_id"] == "89229"


def test_a_query_with_no_hits_is_not_found_and_the_query_string_is_printed():
    """404 is 「no matches」 **and** 「the field name is misspelled」; the query is what tells them apart."""
    fetch = _no_network([])
    row = verify.verify_event(_row(verify={"source": "openfda_device_recall",
                                           "query": 'event_date:"2024-03-01"'}), fetch)

    assert row["verdict"] == "not_found"
    assert row["records"] == 0
    assert row["query"] == 'event_date:"2024-03-01"'
    assert row["witness"] is None
    assert row["drift_days"] is None
    assert "event_date" in verify._line(row), "the printed line has to carry the query that missed"


def test_a_fetch_failure_is_error_and_never_not_found():
    """An outage is 「没量到」. Counting it as 「来源里没有」 would lower the coverage number by accident."""
    fetch = _no_network([], "HTTP 503 Service Unavailable")
    row = verify.verify_event(_row(), fetch)

    assert row["verdict"] == "error"
    assert row["verdict"] != "not_found"
    assert "503" in row["reason"]
    assert row["records"] == 0
    assert row["witness"] is None


def test_records_without_any_usable_date_are_not_counted_as_a_zero_day_agreement():
    undated = {"res_event_number": "1", "product_description": "HeartMate 3", "event_date_posted": ""}
    row = verify.verify_event(_row(), _no_network([undated]))

    assert row["verdict"] == "not_found"
    assert row["records"] == 1
    assert row["drift_days"] is None
    assert "没有可用的日期字段" in row["reason"]


def test_a_row_without_a_declared_source_is_unverifiable_not_a_failure():
    """A 并购 is not in openFDA at all; saying 「这个来源答不了」 is more useful than a silent pass."""
    row = verify.verify_event({"id": "bsx-axonics-2024", "kind": "acquisition", "date": "2024-01-08"}, _no_network([]))

    assert row["verdict"] == "unverifiable"
    assert row["query"] is None
    assert row["witness"] is None
    assert "没有声明一手来源" in row["reason"]


def test_an_unknown_source_declaration_is_unverifiable_and_names_the_source():
    row = verify.verify_event(_row(verify={"source": "google_patents", "query": "x"}), _no_network([]))

    assert row["verdict"] == "unverifiable"
    assert "google_patents" in row["reason"]


def test_a_sample_row_whose_date_is_not_a_date_is_reported_against_the_sample():
    row = verify.verify_event(_row(date="Mai 2024"), _no_network([_HEARTMATE]))

    assert row["verdict"] == "unverifiable"
    assert row["drift_days"] is None
    assert "date 不是日期" in row["reason"]


# --- openFDA transport: 404 is empty, everything else is an error -----------------------------------------


class _Response:
    def __init__(self, payload):
        self._payload = payload

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def test_openfda_reads_404_as_no_matches_and_reports_the_query_url(monkeypatch):
    seen: list[str] = []

    def urlopen(url, timeout=None):
        seen.append(url)
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

    monkeypatch.setattr(verify.urllib.request, "urlopen", urlopen)

    records, error = verify.openfda("recall", 'event_date:"2024-03-01"')

    assert records == []
    assert error is None, "404 is 「no matches」 here; the caller prints the query so a typo is visible"
    assert seen and seen[0].startswith("https://api.fda.gov/device/recall.json?search=")


def test_openfda_reports_a_non_404_http_failure_as_an_error(monkeypatch):
    def urlopen(url, timeout=None):
        raise urllib.error.HTTPError(url, 500, "Internal Server Error", {}, None)

    monkeypatch.setattr(verify.urllib.request, "urlopen", urlopen)

    records, error = verify.openfda("pma", 'trade_name:"780G"')

    assert records == []
    assert error is not None and "500" in error


def test_openfda_reports_a_transport_failure_as_an_error(monkeypatch):
    def urlopen(url, timeout=None):
        raise urllib.error.URLError("getaddrinfo failed")

    monkeypatch.setattr(verify.urllib.request, "urlopen", urlopen)

    records, error = verify.openfda("recall", 'product_description:"HeartMate"')

    assert records == []
    assert error is not None and "URLError" in error


def test_openfda_reads_results_from_a_successful_response(monkeypatch):
    monkeypatch.setattr(verify.urllib.request, "urlopen",
                        lambda url, timeout=None: _Response({"results": [_HEARTMATE]}))

    records, error = verify.openfda("recall", 'product_description:"HeartMate"')

    assert error is None
    assert records == [_HEARTMATE]


# --- a matching date is not a matching device -------------------------------------------------------------


def test_product_words_matched_says_when_only_a_generic_word_is_in_the_witness():
    """2026-12-21: the Masimo date matched a **Rad-G** recall; `Rad-97` / `Radical` were nowhere in the text."""
    witness_text = "Masimo Rad-G, Pulse Oximeter with temperature (W/Sensor), REF:9210, Rx Only,"
    fetch = _no_network([{"res_event_number": "94170", "recalling_firm": "Masimo Corporation",
                          "product_description": witness_text, "event_date_posted": "2024-04-12"}])
    row = verify.verify_event(
        _row(id="masimo-rad97-2024", date="2024-05-01", product_any=["Rad-97", "Radical", "pulse oximeter"],
             verify={"source": "openfda_device_recall", "query": 'recalling_firm:"Masimo"'}),
        fetch)

    assert row["verdict"] == "confirmed", "the verdict is about the date, and the date does match"
    assert row["drift_days"] == -19
    assert row["product_words_matched"] == ["pulse oximeter"]
    assert "Rad-G" in row["witness"]["text"], "the reader has to be able to see the device is not the sample's"


def test_product_words_matched_is_empty_when_the_row_declares_no_product_words():
    assert verify._product_words_matched("HeartMate 3", None) == []
    assert verify._product_words_matched("HeartMate 3", "HeartMate") == []


# --- determinism: the artifact is committed and has to be diffable ---------------------------------------


def test_the_nearest_candidate_is_picked_deterministically_on_a_tie():
    tie = [
        {"date": "2024-04-01", "field": "event_date_posted", "record_id": "20", "text": "", "firm": ""},
        {"date": "2024-02-01", "field": "event_date_initiated", "record_id": "10", "text": "", "firm": ""},
    ]
    from datetime import date as _date

    assert verify._nearest(tie, _date(2024, 3, 1))["field"] == "event_date_initiated"
    assert verify._nearest(list(reversed(tie)), _date(2024, 3, 1))["field"] == "event_date_initiated"
    assert verify._nearest([], _date(2024, 3, 1)) is None


# --- the run: tally, sample sha, and the artifact being about the sample on disk --------------------------


def test_run_records_the_sample_sha256_so_a_stale_artifact_can_be_told_apart(tmp_path):
    sample_file = tmp_path / "sample.json"
    sample_file.write_text(json.dumps({"compiled_at": "2026-12-11", "events": [
        {"id": "a", "kind": "acquisition", "date": "2024-01-08"},
        _row(id="b"),
    ]}, ensure_ascii=False), encoding="utf-8")

    report = verify.run(str(sample_file), fetch=_no_network([_HEARTMATE]))

    digest = hashlib.sha256(sample_file.read_bytes()).hexdigest()
    assert report["sample"]["sha256"] == digest
    assert report["sample"]["events"] == 2
    assert report["summary"] == {"events": 2, "confirmed": 1, "drifted": 0, "not_found": 0,
                                 "unverifiable": 1, "error": 0}
    assert [row["id"] for row in report["events"]] == ["a", "b"]


def test_the_tolerance_is_the_same_number_the_coverage_tool_compares_with():
    assert verify.SAME_EVENT_DAYS == recall_baseline.SAME_EVENT_DAYS


def test_the_committed_artifact_is_about_the_sample_on_disk_now():
    """Edit the sample and this fails until the tool is re-run with network - by design.

    Without it, a stale artifact keeps printing verdicts about the **old** rows, and nothing in the file says so.
    """
    artifact = json.loads(_ARTIFACT_FILE.read_text(encoding="utf-8"))
    sample = json.loads(_SAMPLE_FILE.read_text(encoding="utf-8"))
    digest = hashlib.sha256(_SAMPLE_FILE.read_bytes()).hexdigest()

    assert artifact["sample"]["sha256"] == digest, (
        "docs/radar/RECALL_BASELINE_V0_VERIFICATION.json 是对旧样本的陈述：样本改过但没有重跑 "
        "python tools/ops/recall_baseline_verify.py（需要网络）")
    assert artifact["sample"]["events"] == len(sample["events"])
    assert [row["id"] for row in artifact["events"]] == [event["id"] for event in sample["events"]]
    assert [row["sample_date"] for row in artifact["events"]] == [event["date"] for event in sample["events"]]


def test_the_committed_artifact_summary_is_a_recount_of_its_own_rows():
    artifact = json.loads(_ARTIFACT_FILE.read_text(encoding="utf-8"))
    verdicts = [row["verdict"] for row in artifact["events"]]

    assert set(verdicts) <= _VERDICTS
    assert artifact["summary"] == {"events": len(verdicts),
                                   **{name: verdicts.count(name) for name in
                                      ("confirmed", "drifted", "not_found", "unverifiable", "error")}}
    assert artifact["same_event_days"] == verify.SAME_EVENT_DAYS
    # Every date verdict carries the witness it was decided from - a verdict with no record behind it is a claim.
    for row in artifact["events"]:
        if row["verdict"] in ("confirmed", "drifted"):
            assert row["witness"]["record_id"], f"{row['id']} 判了日期却没有见证记录号"
            assert row["witness"]["date"] and row["witness"]["field"]
            assert isinstance(row["product_words_matched"], list)
        else:
            assert row["witness"] is None


def test_the_committed_artifact_carries_no_machine_specific_path():
    artifact = json.loads(_ARTIFACT_FILE.read_text(encoding="utf-8"))
    path = artifact["sample"]["path"]

    assert path == "docs/radar/RECALL_BASELINE_V0.json"
    assert not Path(path).is_absolute()


# --- what the sample itself has to declare ----------------------------------------------------------------


def test_every_declared_verification_query_is_a_known_source_and_carries_no_date():
    """A query with a date range in it asks the source for the answer, erasing the drift being measured."""
    sample = json.loads(_SAMPLE_FILE.read_text(encoding="utf-8"))
    declared = [event for event in sample["events"] if event.get("verify")]
    assert declared, "样本里没有任何一行声明一手来源，本工具就没有输入了"

    for event in declared:
        spec = event["verify"]
        assert spec["source"] in verify.SOURCES, f"{event['id']}: 未知来源 {spec['source']}"
        query = spec["query"]
        assert query.strip(), f"{event['id']}: verify 里没有 query"
        assert "event_date" not in query and "decision_date" not in query, event["id"]
        assert not re.search(r"\b(19|20)\d{2}\b", query), (
            f"{event['id']}: 查询串里带年份 —— 带日期的查询会把日期漂移抹掉")
        assert spec.get("note", "").strip(), f"{event['id']}: 没有写为什么是这个查询"


# --- the command line writes the artifact and says the thing that matters ---------------------------------


def test_main_prints_the_query_for_a_not_found_row_and_writes_the_artifact(tmp_path, monkeypatch, capsys):
    sample_file = tmp_path / "sample.json"
    sample_file.write_text('{"compiled_at": "2026-12-11", "events": []}', encoding="utf-8")
    out = tmp_path / "verification.json"
    report = {
        "schema": "medradar.recall_baseline_verification.v0",
        "checked_at": "2026-12-20T16:47:35Z",
        "sample": {"path": "sample.json", "sha256": "0" * 64, "compiled_at": "2026-12-11", "events": 1},
        "same_event_days": 90, "what": "",
        "summary": {"events": 1, "confirmed": 0, "drifted": 0, "not_found": 1, "unverifiable": 0, "error": 0},
        "events": [{"id": "x", "kind": "safety_event", "sample_date": "2024-03-01", "verdict": "not_found",
                    "reason": "查询在来源里 0 条命中（可能是字段名写错，见 query）",
                    "query": 'event_date:"2024-03-01"', "records": 0, "witness": None, "drift_days": None,
                    "product_words_matched": []}],
    }
    monkeypatch.setattr(verify, "run", lambda *args, **kwargs: report)

    assert verify.main(["--sample", str(sample_file), "--out", str(out)]) == 0

    printed = capsys.readouterr().out
    assert 'event_date:"2024-03-01"' in printed
    assert json.loads(out.read_text(encoding="utf-8"))["summary"]["not_found"] == 1


def test_main_returns_non_zero_when_a_fetch_failed(tmp_path, monkeypatch, capsys):
    """`error` rows mean the measurement did not happen, so the run must not look like a clean one."""
    sample_file = tmp_path / "sample.json"
    sample_file.write_text('{"events": []}', encoding="utf-8")
    report = {
        "schema": "medradar.recall_baseline_verification.v0", "checked_at": "2026-12-20T16:47:35Z",
        "sample": {"path": "sample.json", "sha256": "0" * 64, "compiled_at": None, "events": 1},
        "same_event_days": 90, "what": "",
        "summary": {"events": 1, "confirmed": 0, "drifted": 0, "not_found": 0, "unverifiable": 0, "error": 1},
        "events": [{"id": "x", "kind": "safety_event", "sample_date": "2024-03-01", "verdict": "error",
                    "reason": "HTTP 503 Service Unavailable", "query": "q", "records": 0, "witness": None,
                    "drift_days": None, "product_words_matched": []}],
    }
    monkeypatch.setattr(verify, "run", lambda *args, **kwargs: report)

    assert verify.main(["--sample", str(sample_file), "--out", str(tmp_path / "v.json")]) == 1
    err = capsys.readouterr().err
    assert "取数失败" in err


def test_main_refuses_a_missing_sample_without_writing_anything(tmp_path, capsys):
    out = tmp_path / "v.json"

    assert verify.main(["--sample", str(tmp_path / "nope.json"), "--out", str(out)]) == 2

    assert not out.exists()
    assert "样本文件不存在" in capsys.readouterr().err
