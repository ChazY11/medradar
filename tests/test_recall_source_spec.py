"""A source we do not have, measured before anyone writes a collector for it.

Round 303, on the brief's first point - 「扩张信息源」. The store holds 44 tables and none of them is a recall.
That matters because the product says two things: 「凭什么上市」 and 「出过什么事」, and recalls are the one
public record that answers both in the same row.

Measured 2026-12-05 against `api.fda.gov/device/recall.json`:

    all (no firm filter)   59,937
    史赛克                  2,155
    捷迈邦美                2,159
    西门子医疗              2,069
    美敦力                  1,938
    波士顿科学              1,466
    雅培                      916
    GE 医疗                   915
    百特                      822
    碧迪                      645

**And the field that makes it worth the work**: a record carries `k_numbers` and `pma_numbers`, so a recall
points at the clearance that let the device onto the market. That joins the two halves of the page that are
currently unrelated blocks, and it is a first-hand chain: recall → `product_res_number` → the 510(k) it cites.

**What it does not carry is measured too, not assumed.** Five records had 26 fields between them and none was
`classification`, `recall_class`, `res_classification` or `health_hazard_evaluation`; `search=classification:"Class I"`
answers `NOT_FOUND`. So the page will not be able to say 「N 起一级召回」, and the document says so before anyone
builds a column for it.

The recall class lives in the FDA's enforcement report, keyed by `product_res_number`. **Its URL shape was not
verified** - `accessdata.fda.gov` answers this host with an anti-bot countdown, the same position as 510(k) and
PMA - so the document records the gap instead of shipping a link it could not open.

This is a specification, not a delivery: `docs/radar/RECALL_SOURCE.md` says 已量清，未采集 and gives tc2 the
column list, the de-duplication key and the sharding strategy.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "radar" / "RECALL_SOURCE.md"


def _text() -> str:
    return DOC.read_text(encoding="utf-8")


def test_the_document_states_it_is_not_collected_yet():
    """A specification that reads like a delivery is the failure this programme keeps finding."""
    text = _text()
    assert "未采集" in text
    assert "规格" in text


def test_it_carries_the_measured_sizes():
    text = _text()
    assert "59,937" in text
    assert "1,938" in text and "美敦力" in text


def test_it_names_the_join_field():
    """`k_numbers` is the reason this source is worth collecting at all."""
    text = _text()
    assert "k_numbers" in text
    assert "pma_numbers" in text
    assert "凭什么上市" in text


def test_it_records_what_the_endpoint_does_not_carry():
    text = _text()
    assert "Class I / II / III" in text or "Class I" in text
    assert "NOT_FOUND" in text
    assert "不带" in text


def test_it_says_the_enforcement_url_was_not_verified():
    """Shipping an unverified link is worse than recording the gap."""
    text = _text()
    assert "没验到" in text
    assert "accessdata.fda.gov" in text


def test_the_column_list_is_concrete_enough_for_a_collector():
    text = _text()
    for column in ("product_res_number", "recalling_firm", "product_code", "reason_for_recall",
                   "root_cause_description", "recall_status", "fetched_at"):
        assert column in text, column


def test_it_warns_against_adding_three_different_bases():
    """MAUDE, recalls and clearances are three vocabularies; the page already carries two of these notes."""
    text = _text()
    assert "不能相加" in text
    assert "MAUDE" in text


def test_the_reproduction_command_is_present():
    text = _text()
    assert "api.fda.gov/device/recall.json" in text
    assert "curl" in text
