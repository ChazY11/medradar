"""R5: `/ops` 上的「证据对账」—— 以及「一个正则套六个来源」那个缺陷的回归测试.

2026-12-14。此前只有 `tools/ops/event_observation_pairing.py` 知道这件事：342 条安全事件里 183 条能对上底层观测、
159 条对不上。而「对不上」有三种完全不同的原因，修法相反。页面上现在给出前两个数，并把判定工具指出来。

编号抽取的关键教训：只用一个 `[PKZ]\\d` 正则会数出 209 条「编号读不出」；按来源分别处理之后只剩 11 条。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, ".")
from medradar.radar.pages import _backing_block, _event_keys  # noqa: E402


def test_a_maude_mdr_key_is_read_as_eight_digits():
    head, value = _event_keys(
        '[{"url": "https://api.fda.gov/device/event.json?search=mdr_report_key:50086458"}]',
        "Medtronic MDR 50086458", "openfda_maude")
    assert (head, value) == ("mdr", "50086458")


def test_a_bfarm_number_comes_out_of_the_url():
    head, value = _event_keys(
        '[{"url": "https://www.bfarm.de/SharedDocs/Kundeninfos/DE/09/2026/54286-26_kundeninfo_de.html"}]',
        "", "bfarm_fsn")
    assert (head, value) == ("bfarm", "54286-26")


def test_a_gov_uk_alert_uses_the_fragment_it_points_at():
    head, value = _event_keys(
        '[{"url": "https://www.gov.uk/drug-device-alerts/field-safety-notices-2026#arrow-intellispace"}]',
        "", "mhra_fsn")
    assert (head, value) == ("slug", "arrow-intellispace")


def test_a_fda_number_still_wins_where_it_exists():
    assert _event_keys('[{"url": "...product_res_number:Z-0637-2027"}]', "", "openfda_recall") == \
        ("fda", "Z-0637-2027")


def test_an_event_without_any_identifier_is_reported_as_such():
    assert _event_keys("[]", "no identifier", "some_source") == (None, None)


def _ledger(root: Path) -> None:
    connection = sqlite3.connect(root / "radar.db")
    connection.executescript(
        """
        CREATE TABLE observation (source_record_id TEXT, source_url TEXT);
        CREATE TABLE intel_event (event_type TEXT, evidence_json TEXT, title TEXT, source_id TEXT);
        """
    )
    connection.execute("INSERT INTO observation VALUES ('510k:K260712', NULL)")
    connection.execute("INSERT INTO observation VALUES ('mdr:50086458', NULL)")
    events = [
        ('safety_event', '[{"url": "search=k_number:K260712"}]', "clearance", "openfda_510k"),
        ('safety_event', '[{"search": "mdr_report_key:50086458"}]', "MDR", "openfda_maude"),
        ('safety_event', "[]", "no identifier at all", "some_source"),
    ]
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?)", events)
    connection.commit()
    connection.close()


def test_an_opaque_record_id_still_pairs_through_the_url(tmp_path):
    """2026-12-14：MHRA 存 `41397028`、FDA 存 UUID、Health Canada 存 `NID:82214` —— 事件端只有 URL。
    ID 配不上不等于「没有观测」，URL 是同一个地址。"""
    connection = sqlite3.connect(tmp_path / "radar.db")
    connection.executescript(
        """
        CREATE TABLE observation (source_record_id TEXT, source_url TEXT);
        CREATE TABLE intel_event (event_type TEXT, evidence_json TEXT, title TEXT, source_id TEXT);
        INSERT INTO observation VALUES ('41397028', 'https://www.gov.uk/drug-device-alerts/field-safety-notices-30-november-to-4-december-2026#arrow-international');
        INSERT INTO intel_event VALUES ('safety_event',
            '[{"url": "https://www.gov.uk/drug-device-alerts/field-safety-notices-30-november-to-4-december-2026#arrow-international"}]',
            'Arrow', 'mhra_fsn');
        """
    )
    connection.commit()
    connection.close()
    html = _backing_block(tmp_path)
    assert "能对上底层观测 <b>1</b> 条" in html


def test_every_unique_evidence_url_is_searched_not_only_first_200(tmp_path):
    """2026-12-30: 202 unique bases existed; truncating to200 dropped two MHRA alerts.

    The complete pool must be searched in bounded SQL batches, so URL number
    201, 202, ... can pair just like URL number1.
    """
    connection = sqlite3.connect(tmp_path / "radar.db")
    connection.executescript(
        """
        CREATE TABLE observation (source_record_id TEXT, source_url TEXT);
        CREATE TABLE intel_event (event_type TEXT, evidence_json TEXT, title TEXT, source_id TEXT);
        """
    )
    observations = []
    events = []
    for index in range(205):
        url = f"https://www.gov.uk/drug-device-alerts/opaque-notice-{index:03d}"
        observations.append((f"opaque-id-{index:03d}", url))
        events.append(("safety_event", f'[{{"url": "{url}"}}]', f"Notice {index}", "mhra_alerts"))
    connection.executemany("INSERT INTO observation VALUES (?,?)", observations)
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?)", events)
    connection.commit()
    connection.close()

    html = _backing_block(tmp_path)
    assert "安全事件 <b>205</b> 条" in html
    assert "能对上底层观测 <b>205</b> 条" in html
    assert "对不上 0 条" in html


def test_the_block_counts_paired_and_unkeyed_separately(tmp_path):
    _ledger(tmp_path)
    html = _backing_block(tmp_path)
    assert "证据对账" in html
    assert "安全事件 <b>3</b> 条" in html
    assert "没有编号 1 条" in html


def test_a_missing_ledger_yields_nothing(tmp_path):
    assert _backing_block(tmp_path) == ""
