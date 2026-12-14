"""R19: 最后一条未配对来自 recall，却因为引文里同时带着 mdr 键而被归类成 MAUDE.

2026-12-14 生产实测（补完 128 条 MAUDE 后）：342 条里 341 条能对上，剩 1 条 `openfda_recall`。

那一条的 evidence 是 `api.fda.gov/device/recall.json?search=product_res_number:Z-0316-2027`，
但引文里同时写着 `mdr_report_key 51243983` —— `_event_keys()` 按顺序先取了 mdr →
`mdr:51243983` 在观测表里不存在，`recall:Z-0316-2027` 存在。

修法：先看事件自己来自哪条线（`openfda_recall` / `product_res_number`），按那条线的号去配。
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar.pages import _event_keys, _observation_ids  # noqa: E402


def _key_for(evidence: str, title: str = "", source: str = "openfda_recall"):
    head, value = _event_keys(evidence, title, source)
    return head, value, _observation_ids(value, head) if head else []


def test_a_recall_event_takes_its_recall_number_even_when_the_quote_carries_an_mdr_key():
    head, value, ids = _key_for(
        '[{"url": "https://api.fda.gov/device/recall.json?search=product_res_number:Z-0316-2027",'
        ' "quote": "product_res_number=Z-0316-2027 mdr_report_key=51243983"}]',
        "Tandem Diabetes Care MDR 51243983（Injury）")
    assert (head, value) == ("fda", "Z-0316-2027")
    assert "recall:Z-0316-2027" in ids


def test_a_pure_maude_event_still_takes_the_mdr_key():
    head, value, ids = _key_for(
        '[{"url": "https://api.fda.gov/device/event.json?search=mdr_report_key:50086458"}]',
        "Medtronic MDR 50086458", "openfda_maude")
    assert (head, value) == ("mdr", "50086458")
    assert "mdr:50086458" in ids
