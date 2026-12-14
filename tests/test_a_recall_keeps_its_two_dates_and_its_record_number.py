"""Dot #926 — a recall has two dates and two numbers, and they are not interchangeable.

Measured against the openFDA record for TREO / Z-0611-2027 on 2026-12-14:

    event_date_initiated = 2026-11-03   (the day the firm started the recall)
    event_date_posted    = 2026-12-04   (the day FDA published the record)
    res_event_number     = 100260       (the recall EVENT — may cover several product records)
    cfres_id             = 223818       (the recall RECORD)
    product_res_number   = Z-0611-2027  (the product record openFDA publishes)

What the old code did:

    posted = row.get("event_date_posted") or row.get("event_date_initiated")
    event_date=posted, source_published_at=posted     -> the initiation date was lost, so the
                                                        card said the recall "happened" when FDA
                                                        posted it
    number = row.get("product_res_number") or row.get("res_event_number")
                                                      -> an event number is not a record number

And the FDA page for the record: `res.cfm?id=<cfres_id>` returns the TREO page (HTTP 200, contains
TREO and Z-0611-2027); `res.cfm?id=<res_event_number>` returns an empty "Class Device Recall" page.
"""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

regulatory = pytest.importorskip("medradar.intelligence.events.regulatory")
model = pytest.importorskip("medradar.data_pipeline.model")

TREO_ROW = {
    "recalling_firm": "Bolton Medical Inc.",
    "product_description": "Generic Name: TREO\nGeneric Name: TREO Abdominal Stent-Graft System",
    "product_res_number": "Z-0611-2027",
    "res_event_number": "100260",
    "cfres_id": "223818",
    "event_date_initiated": "2026-11-03",
    "event_date_posted": "2026-12-04",
    "root_cause_description": "Under Investigation by firm",
}


def _one(rows):
    events = regulatory._events_from_recall(rows, window=60)
    assert len(events) == 1
    return events[0]


def test_the_initiated_date_is_the_event_date_and_the_posted_date_is_the_publication():
    event = _one([TREO_ROW])
    assert event.event_date == "2026-11-03", "事件发生在厂商发起召回的日子"
    assert event.source_published_at == "2026-12-04", "FDA 公开这条记录的日子"


def test_the_firm_initiated_date_is_kept_in_extra_even_when_only_posted_is_used():
    row = dict(TREO_ROW)
    row.pop("event_date_initiated")
    event = _one([row])
    assert event.event_date == "2026-12-04"
    assert event.extra["event_date_initiated"] is None
    assert event.extra["event_date_posted"] == "2026-12-04"


def test_the_event_number_is_not_used_as_the_record_number():
    row = dict(TREO_ROW)
    row.pop("product_res_number")  # only the event number left
    assert regulatory._events_from_recall([row], window=60) == [], (
        "没有产品记录号就不能造出一条指向不存在记录的事件")


def test_the_event_number_is_kept_but_labelled_as_the_event_number():
    event = _one([TREO_ROW])
    assert event.extra["recall_number"] == "Z-0611-2027"
    assert event.extra["recall_event_number"] == "100260"
    assert event.extra["cfres_id"] == "223818"


def test_the_evidence_quote_carries_both_dates():
    event = _one([TREO_ROW])
    quote = event.evidence[0].quote
    assert "event_date_initiated=2026-11-03" in quote
    assert "event_date_posted=2026-12-04" in quote


def test_the_fda_record_link_uses_the_cfres_id_not_the_event_number():
    spec = model.SOURCES["openfda_recall"] if hasattr(model, "SOURCES") else None
    if spec is None:
        pytest.skip("SOURCES 不在 model 模块顶层")
    url = spec.official_url("Z-0611-2027", TREO_ROW)
    assert "id=223818" in url
    assert "100260" not in url


def test_upsert_corrects_an_event_date_written_wrong_before(tmp_path):
    """第一次写错的 event_date 必须能被重跑纠正（COALESCE 会让旧值永远活着）。"""
    store_mod = pytest.importorskip("medradar.intelligence.events.store")
    event = _one([TREO_ROW])
    path = tmp_path / "radar.db"
    with store_mod.EventStore(path) as store:
        store.upsert(event, source_id="openfda_recall")
        # 模拟修复前落库：event_date 是 FDA 发布日，签名也是那时候的
        store.connection.execute(
            "UPDATE intel_event SET event_date='2026-12-04', content_signature='stale' WHERE event_id=?",
            (event.event_id,))
        store.connection.commit()
        outcome = store.upsert(event, source_id="openfda_recall")
        row = store.connection.execute(
            "SELECT event_date FROM intel_event WHERE event_id=?", (event.event_id,)).fetchone()
    assert outcome == "updated"
    assert row[0] == "2026-11-03", "重跑后应改回厂商发起日"


def test_rekey_moves_a_stale_event_to_its_corrected_id(tmp_path):
    """迁移工具：旧行（event_date=发布日）→ 新事件（发起日）+ 删旧行。"""
    import importlib.util

    tool = ROOT / "tools" / "ops" / "rekey_recall_events.py"
    spec = importlib.util.spec_from_file_location("rekey_recall_events", tool)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    store_mod = pytest.importorskip("medradar.intelligence.events.store")

    stale = dict(TREO_ROW)
    stale["event_date_initiated"] = "2026-12-04"
    stale["event_date_posted"] = "2026-12-04"
    event = _one([stale])
    path = tmp_path / "radar.db"
    with store_mod.EventStore(path) as store:
        store.upsert(event, source_id="openfda_recall")
    counts = module.rekey(str(path), fetch=lambda number: TREO_ROW)
    assert counts["rekeyed"] == 1, counts
    with store_mod.EventStore(path) as store:
        rows = store.connection.execute(
            "SELECT event_id, event_date, source_published_at FROM intel_event").fetchall()
    assert len(rows) == 1, "旧行必须删掉，不能留一条重复的僵尸"
    assert rows[0][1] == "2026-11-03"
    assert rows[0][2] == "2026-12-04"


def test_rekey_keeps_the_old_first_detected_time(tmp_path):
    import importlib.util

    tool = ROOT / "tools" / "ops" / "rekey_recall_events.py"
    spec = importlib.util.spec_from_file_location("rekey_recall_events", tool)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    store_mod = pytest.importorskip("medradar.intelligence.events.store")

    stale = dict(TREO_ROW)
    stale["event_date_initiated"] = "2026-12-04"
    path = tmp_path / "radar.db"
    with store_mod.EventStore(path) as store:
        store.upsert(_one([stale]), source_id="openfda_recall")
        store.connection.execute(
            "UPDATE intel_event SET first_detected_at='2026-12-11T15:07:44+00:00', "
            "content_signature='stale'")
        store.connection.commit()
    module.rekey(str(path), fetch=lambda number: TREO_ROW)
    with store_mod.EventStore(path) as store:
        first = store.connection.execute(
            "SELECT first_detected_at FROM intel_event").fetchone()[0]
    assert first == "2026-12-11T15:07:44+00:00", "迁移不能把发现时刻重置成今天"


def test_rekey_merges_a_colliding_event_id_instead_of_deleting(tmp_path):
    """同厂同日 → 按 schema 是同一个事件：旧行的召回号并入 extra.recall_numbers，证据并集，不丢数据。"""
    import importlib.util

    tool = ROOT / "tools" / "ops" / "rekey_recall_events.py"
    spec = importlib.util.spec_from_file_location("rekey_recall_events", tool)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    store_mod = pytest.importorskip("medradar.intelligence.events.store")

    stale = dict(TREO_ROW)
    stale["event_date_initiated"] = "2026-12-04"
    corrected_id = _one([TREO_ROW]).event_id
    path = tmp_path / "radar.db"
    with store_mod.EventStore(path) as store:
        store.upsert(_one([stale]), source_id="openfda_recall")
        # 另一条事件已经占着修正后的 id，并带着自己的召回号与发现时间
        store.connection.execute(
            "INSERT INTO intel_event (event_id, event_type, status, title, summary, source_id, "
            "extra_json, first_detected_at, updated_at, evidence_json) "
            "VALUES (?, 'safety_event', 'completed', '另一个', '', 'openfda_recall', "
            "'{\"recall_number\": \"Z-9999-2027\"}', '2026-12-10T00:00:00+00:00', "
            "'2026-12-10T00:00:00+00:00', '[{\"url\": \"https://api.fda.gov/device/recall.json?search=product_res_number:Z-9999-2027\"}]')",
            (corrected_id,))
        store.connection.commit()
    counts = module.rekey(str(path), fetch=lambda number: TREO_ROW)
    assert counts.get("merged") == 1 and counts["rekeyed"] == 0, counts
    with store_mod.EventStore(path) as store:
        rows = store.connection.execute("SELECT extra_json, evidence_json FROM intel_event").fetchall()
    assert len(rows) == 1
    ex = json.loads(rows[0][0])
    assert set(ex.get("recall_numbers") or []) == {"Z-0611-2027", "Z-9999-2027"}
    assert len(json.loads(rows[0][1])) == 2, "两条记录的证据都要在"


def test_a_recall_that_collided_with_an_mdr_is_split_back_apart(tmp_path):
    """召回与 MAUDE 同日同厂 → 同一个 event_id，后写的覆盖了 MAUDE 行的 source_id。"""
    import importlib.util

    tool = ROOT / "tools" / "ops" / "rekey_recall_events.py"
    spec = importlib.util.spec_from_file_location("rekey_recall_events", tool)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    store_mod = pytest.importorskip("medradar.intelligence.events.store")

    recall_row = {
        "recalling_firm": "Tandem Diabetes Care, Inc.",
        "product_description": "Tandem Mobi Insulin Pump",
        "product_res_number": "Z-0316-2027",
        "res_event_number": "99851",
        "cfres_id": "223000",
        "event_date_initiated": "2026-09-23",
        "event_date_posted": "2026-10-30",
        "root_cause_description": "under investigation",
    }
    path = tmp_path / "radar.db"
    with store_mod.EventStore(path) as store:
        store.connection.execute(
            "INSERT INTO intel_event (event_id, event_type, status, title, summary, source_id, "
            "event_date, source_published_at, extra_json, evidence_json, first_detected_at, updated_at, "
            "content_signature) VALUES (?, 'safety_event', 'completed', ?, '', 'openfda_recall', "
            "'2026-10-30', '2026-10-30', ?, ?, '2026-12-09T14:46:49+00:00', '2026-12-09T14:46:49+00:00', NULL)",
            ("ev_maude", "Tandem Diabetes Care MDR 51243983（Injury）",
             json.dumps({"mdr_report_key": "51243983", "window_days": 60}),
             json.dumps([
                 {"url": "https://api.fda.gov/device/recall.json?search=product_res_number:Z-0316-2027"},
                 {"url": "https://api.fda.gov/device/event.json?search=mdr_report_key:51243983"}])))
        store.connection.commit()
    counts = module.rekey(str(path), fetch=lambda number: recall_row,
                          fetch_maude=None if False else None) if False else module.rekey(
        str(path), fetch=lambda number: recall_row)
    assert counts.get("restored") == 1, counts
    with store_mod.EventStore(path) as store:
        rows = store.connection.execute(
            "SELECT event_id, source_id, event_date, evidence_json, first_detected_at "
            "FROM intel_event ORDER BY event_date").fetchall()
    assert len(rows) == 2, "一条 MAUDE 行 + 一条新的召回事件"
    maude = [r for r in rows if r[0] == "ev_maude"][0]
    assert maude[1] == "openfda_maude"
    assert "event.json" in maude[3] and "recall.json" not in maude[3]
    recall = [r for r in rows if r[0] != "ev_maude"][0]
    assert recall[2] == "2026-09-23", "召回用发起日，不再撞 MAUDE 的 2026-10-30"
    assert recall[4] == "2026-12-09T14:46:49+00:00", "首次发现时间沿用原合并行，不写成迁移时刻"
