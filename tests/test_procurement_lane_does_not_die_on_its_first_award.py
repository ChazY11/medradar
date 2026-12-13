"""The procurement lane crashed on its first award for 9.7 hours; `|| true` hid it.

Measured on production, 2026-12-13 (round 324), running the lane exactly as `scan_events.sh` does:

    $ python tools/ops/scan_procurement.py --intel-db …/medradar.sqlite --limit 300 --store …/radar.db
      File "tools/ops/scan_procurement.py", line 102, in record_observations
        observation_id, SOURCE_ID, award, RECORD_TYPE, award,
      NameError: name 'observation_id' is not defined

Line 66 computes `obs_id = canonical_observation_id(SOURCE_ID, award)`. The INSERT at line 102 was
still named `observation_id` — one rename missed one use, so **every** award hit the NameError and
the whole lane died before storing anything. `medradar-reference` reported it as a stall
(`procurement 最后成功 9.7 小时前`), and the two-hourly step recorded only `ok: false, found=0`,
which reads exactly like "the source had nothing".

This test calls the function that crashed, with a minimal observation table, so a rename that misses
a use fails here instead of in production.
"""

from __future__ import annotations

import sqlite3
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "ops"))

import scan_procurement  # noqa: E402


def _schema() -> str:
    """用产品自己的 DDL，不要手写：手写的那份缺列，会让测试红在一个假问题上。

    第 324 轮：第一版手写 `observation_version` 少了 `version_seq`，测试失败在
    `sqlite3.OperationalError: table observation_version has no column named version_seq`——
    那是我的测试错了，不是代码错了。真实 DDL 在 `medradar/radar/ledger.py` 的 `SCHEMA`。
    """
    from medradar.radar import ledger

    return ledger.SCHEMA


def test_one_award_is_stored_without_a_name_error(tmp_path):
    store = tmp_path / "radar.db"
    connection = sqlite3.connect(store)
    connection.executescript(_schema())
    connection.close()

    award = {
        "procurement_id": "TEST-AWARD-001",
        "supplier": "ACME",
        "buyer": "VA",
        "contract_value": 1000,
        "period_start": "2026-11-01",
        "source_url": "https://example.test/award/TEST-AWARD-001",
        "description": "infusion pump",
    }
    result = scan_procurement.record_observations(store, [award], run_id="run-test")

    assert result["inserted"] == 1
    connection = sqlite3.connect(store)
    row = connection.execute(
        "SELECT observation_id, source_record_id FROM observation").fetchone()
    connection.close()
    assert row is not None
    assert row[1] == "TEST-AWARD-001"
    # `observation_id` 是内容标识（32 位十六进制），不是"源名前缀"——第一版断言写错了，
    # 红在断言而不是代码上。这里比对它与 `canonical_observation_id` 的结果一致。
    assert row[0] == scan_procurement.canonical_observation_id(
        scan_procurement.SOURCE_ID, "TEST-AWARD-001")


def test_a_second_run_updates_instead_of_crashing(tmp_path):
    """The lane re-runs every two hours; the idempotent path must work too."""
    store = tmp_path / "radar.db"
    connection = sqlite3.connect(store)
    connection.executescript(_schema())
    connection.close()
    award = {"procurement_id": "TEST-AWARD-002", "supplier": "ACME", "buyer": "VA",
             "contract_value": 500, "period_start": "2026-11-02", "source_url": "u"}

    first = scan_procurement.record_observations(store, [award], run_id="run-1")
    second = scan_procurement.record_observations(store, [award], run_id="run-2")

    assert first["inserted"] == 1
    assert second["updated"] == 1
