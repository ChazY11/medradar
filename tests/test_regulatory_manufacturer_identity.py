"""Regulatory manufacturer entities gain canonical IDs only from the curated alias table."""
from __future__ import annotations

from dataclasses import replace
import pytest

from medradar.intelligence.events.regulatory import (
    _events_from_510k, _events_from_pma, _events_from_recall, _events_from_maude,
)
from medradar.intelligence.events.schema import Entity


def _one(builder, row):
    return builder([row], window=30)[0]


CASES = [
    ("510k", _events_from_510k, {"k_number": "K262831", "applicant": "Medtronic, Inc.", "device_name": "Monitor", "decision_date": "2026-12-02", "decision_code": "SESE"}, "medtronic"),
    ("pma", _events_from_pma, {"pma_number": "P160035", "supplement_number": "S042", "applicant": "Abbott Medical", "trade_name": "Device", "decision_date": "2026-12-09", "decision_code": "APPR"}, "abbott"),
    ("recall", _events_from_recall, {"product_res_number": "Z-0739-2027", "recalling_firm": "Boston Scientific Corporation", "product_description": "Monitor", "event_date_initiated": "2026-11-16", "event_date_posted": "2026-12-22"}, "boston scientific"),
    ("maude", _events_from_maude, {"mdr_report_key": "M1", "date_received": "20261201", "event_type": "Injury", "device": [{"manufacturer_d_name": "Stryker Corporation"}]}, "stryker"),
]


@pytest.mark.parametrize("label,builder,row,expected_id", CASES)
def test_curated_known_manufacturer_gets_identifier_without_renaming(label, builder, row, expected_id):
    event = _one(builder, row)
    entity = event.entities[0]
    raw = entity.raw
    assert entity.role == "manufacturer" and raw
    assert entity.name == raw  # literal source name preserved
    assert entity.identifier == expected_id and entity.resolved_by == "alias"
    # Identifier-only enrichment must not change the deterministic event identity.
    legacy = replace(event, entities=[Entity(name=raw, role="manufacturer", raw=raw)])
    assert event.event_id == legacy.event_id


@pytest.mark.parametrize("label,builder,row,expected_id", CASES)
def test_unknown_subsidiary_or_suffix_variant_stays_verbatim(label, builder, row, expected_id):
    changed = dict(row)
    if label == "510k":
        changed["applicant"] = "Uncharted Surgical Robotics Corporation"
    elif label == "pma":
        changed["applicant"] = "Proverum, Ltd."
    elif label == "recall":
        changed["recalling_firm"] = "Unknown Recalling Devices, Inc."
    else:
        changed["device"] = [{"manufacturer_d_name": "Proverum, Ltd."}]
    entity = _one(builder, changed).entities[0]
    assert entity.identifier is None and entity.resolved_by == "verbatim"
    assert entity.name == entity.raw


@pytest.mark.parametrize("label,builder,row,expected_id,subsidiary", [
    ("510k-minimed", _events_from_510k, dict(CASES[0][2]), "medtronic", "Medtronic MiniMed, Inc."),
    ("pma-ethicon", _events_from_pma, dict(CASES[1][2]), "johnson & johnson", "ETHICON, INC."),
    ("recall-xomed", _events_from_recall, dict(CASES[2][2]), "medtronic", "Medtronic Xomed, Inc."),
    ("maude-covidien", _events_from_maude, dict(CASES[3][2]), "medtronic", "Covidien LP"),
])
def test_curated_registry_subsidiaries_map_to_parent_without_renaming(label, builder, row, expected_id, subsidiary):
    if label.startswith("510k"):
        row["applicant"] = subsidiary
    elif label.startswith("pma"):
        row["applicant"] = subsidiary
    elif label.startswith("recall"):
        row["recalling_firm"] = subsidiary
    else:
        row["device"] = [{"manufacturer_d_name": subsidiary}]
    event = _one(builder, row)
    entity = event.entities[0]
    assert entity.identifier == expected_id and entity.resolved_by == "alias"
    assert entity.name == entity.raw == subsidiary
    legacy = replace(event, entities=[Entity(name=subsidiary, role="manufacturer", raw=subsidiary)])
    assert event.event_id == legacy.event_id


def test_missing_manufacturer_keeps_existing_fallback_name():
    ev = _one(_events_from_510k, {"k_number": "K1", "device_name": "Device", "decision_date": "2026-12-01"})
    e = ev.entities[0]
    assert e.name == "（无申请人）" and e.raw == "" and e.resolved_by == "verbatim" and e.identifier is None
