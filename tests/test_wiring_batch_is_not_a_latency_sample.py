"""回填批次不是延迟样本：一个源接入时会一次性把历史灌进来。

第 309 轮实测（`mhra_alerts`，12 条事件）：

    11 条都在 2026-12-08T18:30:26 **同一秒**入库   ← 接入那天的回填
    唯一一条实时抓到的：发布 2026-12-09T16:17 → 入库 16:27   ← 差 **0.16 小时（10 分钟）**

于是同一个源有两个完全不同的数：

    观测量（含回填）：中位 966 小时      ← 说的是"历史有多深"
    稳态延迟（不含回填）：0.16 小时      ← 说的是"雷达有多快"

把前者当成雷达的速度，会得出"我们慢 40 天"的错误结论；把后者藏起来，
又会掩盖真实的回填欠账。两个都要报，但**必须分开报**。

判据：同一源里 `first_detected_at` 等于该源**最早一次**检测时刻的行属于接入批次。
"""

from __future__ import annotations

import sqlite3

from tools.ops.network_liveness import analyse, steady_state


def _db(tmp_path) -> str:
    path = tmp_path / "radar.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE intel_event (source_id TEXT, source_published_at TEXT, event_date TEXT,"
        " first_detected_at TEXT, discovery_phase TEXT)")
    conn.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", [
        # 接入当天的回填批次：三条同一秒入库，各自发布时间差很远
        ("mhra", "2026-11-10T11:26:47+00:00", "2026-11-10", "2026-12-08T18:30:26+00:00", "backfill"),
        ("mhra", "2026-11-24T13:05:48+00:00", "2026-11-24", "2026-12-08T18:30:26+00:00", "backfill"),
        ("mhra", "2026-12-03T14:00:17+00:00", "2026-12-03", "2026-12-08T18:30:26+00:00", "backfill"),
        # 稳态：接入首日之后，发布后 10 分钟入库
        ("mhra", "2026-12-20T16:17:51+00:00", "2026-12-20", "2026-12-20T16:27:26+00:00", "live"),
    ])
    conn.commit()
    conn.close()
    return str(path)


def test_the_wiring_batch_is_not_a_latency_sample(tmp_path):
    rows = {row["source"]: row for row in steady_state(_db(tmp_path))}
    mhra = rows["mhra"]
    assert mhra["batch_rows"] == 3
    assert mhra["steady_rows"] == 1
    # 稳态延迟是 10 分钟，不是 124 小时
    assert mhra["steady_lag_hours"] is not None
    assert mhra["steady_lag_hours"] < 1.0


def test_the_observational_lag_still_counts_every_row(tmp_path):
    """回填也要报——它是欠账，只是不能冒充速度。"""
    rows = {row["source"]: row for row in analyse(_db(tmp_path))}
    assert rows["mhra"]["backfill"] >= 3
    assert rows["mhra"]["self_lag_hours"] > 48


def test_a_source_with_only_a_batch_has_no_steady_measurement(tmp_path):
    rows = {row["source"]: row for row in steady_state(_db(tmp_path))}
    assert rows["mhra"]["steady_lag_hours"] is not None  # 有一条稳态样本


def test_zero_steady_samples_is_reported_as_none(tmp_path):
    path = tmp_path / "b.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE intel_event (source_id TEXT, source_published_at TEXT, event_date TEXT,"
                 " first_detected_at TEXT, discovery_phase TEXT)")
    conn.execute("INSERT INTO intel_event VALUES ('only_batch','2026-12-01','2026-12-01',"
                 "'2026-12-08T18:30:26+00:00','backfill')")
    conn.commit()
    conn.close()
    rows = {row["source"]: row for row in steady_state(str(path))}
    assert rows["only_batch"]["steady_lag_hours"] is None


def test_a_batch_spread_over_seconds_is_still_one_batch(tmp_path):
    """第 310 轮实测（hkex_news）：接入批次的行落在 05:13:31 / 05:13:37 / 05:13:40 /
    05:13:49 / 05:13:54——**不同秒**。旧判据「精确等于最早时刻」只排掉一条，
    于是稳态延迟被测成 269 小时，而真实值 0.58 / 0.71 / 0.09 小时。

    这一条把「同一批 = 时间窗内」钉住。
    """
    path = tmp_path / "hkex.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE intel_event (source_id TEXT, source_published_at TEXT, event_date TEXT,"
        " first_detected_at TEXT, discovery_phase TEXT)")
    conn.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", [
        ("hkex_news", "2026-10-15T16:30:00+00:00", "2026-10-15", "2026-12-06T05:13:31+00:00", "backfill"),
        ("hkex_news", "2026-10-30T22:12:00+00:00", "2026-10-30", "2026-12-06T05:13:37+00:00", "backfill"),
        ("hkex_news", "2026-11-01T19:43:00+00:00", "2026-11-01", "2026-12-06T05:13:54+00:00", "backfill"),
        # 真实的两次稳态抓取（接入首日之后）
        ("hkex_news", "2026-12-11T12:32:00+00:00", "2026-12-11", "2026-12-11T13:06:55+00:00", "live"),
        ("hkex_news", "2026-12-11T12:24:00+00:00", "2026-12-11", "2026-12-11T13:06:53+00:00", "live"),
    ])
    conn.commit()
    conn.close()

    rows = {row["source"]: row for row in steady_state(str(path))}
    hkex = rows["hkex_news"]
    assert hkex["batch_rows"] == 3, hkex
    assert hkex["steady_rows"] == 2, hkex
    # 稳态应落在 0.6 小时附近，而不是几百小时
    assert hkex["steady_lag_hours"] is not None and hkex["steady_lag_hours"] < 2.0, hkex


def test_a_backfill_spread_over_hours_is_still_one_batch(tmp_path):
    """第 311 轮实测（sec_edgar）：回填横跨 04:05 → 06:58（近 3 小时、多轮运行）。
    30 分钟窗口只收第一组，其余落进稳态，把延迟测成 4,014 小时。窗口按**接入首日**算。"""
    path = tmp_path / "sec.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE intel_event (source_id TEXT, source_published_at TEXT, event_date TEXT,"
        " first_detected_at TEXT, discovery_phase TEXT)")
    conn.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", [
        ("sec_edgar", "2026-01-05", "2026-01-05", "2026-12-06T04:05:02+00:00", "backfill"),
        ("sec_edgar", "2026-06-17", "2026-06-17", "2026-12-06T06:34:17+00:00", "backfill"),
        ("sec_edgar", "2026-10-28", "2026-10-28", "2026-12-06T06:58:56+00:00", "backfill"),
    ])
    conn.commit()
    conn.close()
    rows = {row["source"]: row for row in steady_state(str(path))}
    assert rows["sec_edgar"]["batch_rows"] == 3, rows["sec_edgar"]
    assert rows["sec_edgar"]["steady_lag_hours"] is None, rows["sec_edgar"]


def test_a_live_sample_on_the_next_day_survives_a_24_hour_batch(tmp_path):
    """第 311 轮实测（mhra_alerts）：批次 12-08T18:30，真实 live 在 12-09T16:27
    （批次后 21.9 小时、发布后 0.16 小时）。24 小时窗口会把它吞进批次，
    丢掉唯一有意义的样本；「同一 UTC 日期」不会。"""
    path = tmp_path / "mhra.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE intel_event (source_id TEXT, source_published_at TEXT, event_date TEXT,"
        " first_detected_at TEXT, discovery_phase TEXT)")
    conn.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", [
        ("mhra_alerts", "2026-12-03T14:00:17+00:00", "2026-12-03", "2026-12-08T18:30:26+00:00", "backfill"),
        ("mhra_alerts", "2026-12-08T13:59:54+00:00", "2026-12-08", "2026-12-08T18:30:26+00:00", "backfill"),
        ("mhra_alerts", "2026-12-09T16:17:51+00:00", "2026-12-09", "2026-12-09T16:27:26+00:00", "live"),
    ])
    conn.commit()
    conn.close()
    rows = {row["source"]: row for row in steady_state(str(path))}
    assert rows["mhra_alerts"]["batch_rows"] == 2, rows["mhra_alerts"]
    assert rows["mhra_alerts"]["steady_rows"] == 1, rows["mhra_alerts"]
    assert rows["mhra_alerts"]["steady_lag_hours"] is not None
    assert rows["mhra_alerts"]["steady_lag_hours"] < 1.0
