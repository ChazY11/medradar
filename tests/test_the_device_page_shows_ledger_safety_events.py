"""R20: 设备页「有安全信号吗」还要穿雷达流（intel_event），不只穿参考库的失效索引.

2026-12-14。上一轮把 128 条 MAUDE 观测补进了账本，但 `/device` 的「有没有安全信号」只看参考库的
`maude_failure_index`（按型号/品牌回填），**读者在设备页看不到这些事件**，就会读成「这台没有安全信号」。

匹配是整词组：品牌名 ≥6 字符、公司名取第一个逗号前那一段、公司名第一个词 ≥6 字符 —— 太短的词不猜。
R21：返回 (条数, 前 3 条标题) —— 光给一个数，读者还得跳走去别处看是哪几条。
"""
from __future__ import annotations

import sqlite3
import sys

sys.path.insert(0, ".")
from medradar.radar.pages import _safety_events_in_ledger  # noqa: E402


def _ledger(root, titles):
    connection = sqlite3.connect(root / "radar.db")
    connection.executescript(
        "CREATE TABLE intel_event (event_type TEXT, title TEXT, first_detected_at TEXT, extra_json TEXT);")
    for index, title in enumerate(titles):
        connection.execute("INSERT INTO intel_event VALUES ('safety_event', ?, ?, '{}')",
                           (title, f"2026-12-{10 + index:02d}T00:00:00+00:00"))
    connection.execute("INSERT INTO intel_event VALUES ('regulatory_approval', 'Medtronic approval', '2026-12-01T00:00:00+00:00', '{}')")
    connection.commit()
    connection.close()


def test_it_counts_only_safety_events_by_company_name(tmp_path, monkeypatch):
    _ledger(tmp_path, ["Medtronic · pacemaker recall", "Respironics, Inc. MDR 50641741",
                       "Philips · CPAP"])
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    total, titles = _safety_events_in_ledger("SomeBrand", "Medtronic, Inc.")
    assert total == 1
    assert titles == ["Medtronic · pacemaker recall"]
    assert _safety_events_in_ledger("Respironics", "")[0] == 1
    assert _safety_events_in_ledger("Philips CPAP", "Philips")[0] == 1


def test_it_lists_at_most_three_titles_newest_first(tmp_path, monkeypatch):
    _ledger(tmp_path, ["Medtronic · a", "Medtronic · b", "Medtronic · c", "Medtronic · d"])
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    total, titles = _safety_events_in_ledger("Medtronic, Inc.", "Medtronic, Inc.")
    assert total == 4
    assert len(titles) == 3
    assert titles[0] == "Medtronic · d"


def test_a_short_name_is_not_guessed(tmp_path, monkeypatch):
    """两三个字母的品牌会匹配到一大堆别的。"""
    _ledger(tmp_path, ["GE · something"])
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    assert _safety_events_in_ledger("GE", "GE") == (0, [])


def test_a_device_level_match_comes_through_the_observation_payload(tmp_path, monkeypatch):
    """器械级：事件引用的 MDR 号 → 观测 payload 的 brand_name 与这台器械的品牌名完全相同。"""
    connection = sqlite3.connect(tmp_path / "radar.db")
    connection.executescript(
        """
        CREATE TABLE intel_event (event_type TEXT, title TEXT, extra_json TEXT, first_detected_at TEXT);
        CREATE TABLE observation (observation_id TEXT, source_record_id TEXT);
        CREATE TABLE observation_version (observation_id TEXT, payload TEXT);
        INSERT INTO observation VALUES ('o1', 'mdr:50641741');
        INSERT INTO observation_version VALUES ('o1', '{"brand_name": "Philips CPAP Device"}');
        INSERT INTO intel_event VALUES ('safety_event', 'Respironics MDR 50641741（Malfunction）',
            '{"mdr_report_key": "50641741"}', '2026-12-10T00:00:00+00:00');
        """
    )
    connection.commit()
    connection.close()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    total, titles = _safety_events_in_ledger("Philips CPAP Device", "Respironics, Inc.")
    assert total == 1
    assert titles and "50641741" in titles[0]


def test_a_recall_matches_on_the_products_code_only_for_the_same_company(tmp_path, monkeypatch):
    """Round 13 (real Chrome /device?query=K250854): a product code is a category (MHX = many patient monitors),
    not this device. Comen's page listed Advanced Instrumentations' recall and BfArM Shenzhen Mindray notices as
    related safety events. The payload's own firm must name this company for a same-code recall to count."""
    connection = sqlite3.connect(tmp_path / "radar.db")
    connection.executescript(
        """
        CREATE TABLE intel_event (event_type TEXT, title TEXT, extra_json TEXT, first_detected_at TEXT);
        CREATE TABLE observation (observation_id TEXT, source_record_id TEXT);
        CREATE TABLE observation_version (observation_id TEXT, payload TEXT);
        INSERT INTO observation VALUES ('o2', 'recall:Z-0316-2027');
        INSERT INTO observation_version VALUES ('o2', '{"product_code": "OUR", "recalling_firm": "Acme Medical, Inc."}');
        INSERT INTO intel_event VALUES ('safety_event', '某召回 Z-0316-2027',
            '{"recall_number": "Z-0316-2027"}', '2026-12-10T00:00:00+00:00');
        INSERT INTO observation VALUES ('o3', 'recall:Z-9999-2027');
        INSERT INTO observation_version VALUES ('o3', '{"product_code": "OUR", "recalling_firm": "Globex Corporation"}');
        INSERT INTO intel_event VALUES ('safety_event', '另一召回 Z-9999-2027',
            '{"recall_number": "Z-9999-2027"}', '2026-12-11T00:00:00+00:00');
        INSERT INTO observation VALUES ('o4', 'recall:Z-8888-2027');
        INSERT INTO observation_version VALUES ('o4', '{"product_code": "OUR"}');
        INSERT INTO intel_event VALUES ('safety_event', '无厂商字段召回 Z-8888-2027',
            '{"recall_number": "Z-8888-2027"}', '2026-12-12T00:00:00+00:00');
        """
    )
    connection.commit()
    connection.close()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    total, titles = _safety_events_in_ledger("Acme Monitor X1", "Acme Medical, Inc.", product_codes=("OUR",))
    assert total == 1 and "Z-0316-2027" in titles[0]          # only Acme's own recall
    assert _safety_events_in_ledger("", "", product_codes=("OUR",))[0] == 0   # no company -> cannot attribute
    assert _safety_events_in_ledger("Globex Monitor", "Globex Corporation", product_codes=("OUR",))[0] == 1
    assert _safety_events_in_ledger("Acme Monitor X1", "Acme Medical, Inc.", product_codes=("XYZ",))[0] == 0


def test_a_city_word_in_a_company_name_does_not_pull_in_another_shenzhen_company(tmp_path, monkeypatch):
    """Real Chrome 2026-12-29, Comen K250854: first word "Shenzhen" matched BfArM titles for Shenzhen Mindray.
    The distinctive token is COMEN; a Mindray notice is not Comen's device event."""
    _ledger(tmp_path, [
        "德国 BfArM · 现场安全通告 · Shenzhen Mindray Bio-Medical Electronics Co., Ltd. · Central Monitoring System",
        "Advanced Instrumentations, Inc. 召回 Patient Monitor MHX（Z-0711-2026）",
        "Shenzhen Comen Medical Instruments Co.,Ltd 召回 Patient Monitor（Z-2201-2026）",
    ])
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    total, titles = _safety_events_in_ledger("Multi-parameter Patient Monitor (N10)", "Shenzhen Comen Medical Instruments Co.,Ltd", product_codes=("MHX",))
    assert total == 1, titles
    assert "Comen" in titles[0] and "Mindray" not in " ".join(titles) and "Advanced" not in " ".join(titles)
    # the same city prefix with a different distinctive token does not match Comen's event either
    assert _safety_events_in_ledger("Central Monitoring System", "Shenzhen Mindray Bio-Medical Electronics Co., Ltd.")[0] == 1


def test_a_brand_with_a_model_suffix_still_matches(tmp_path, monkeypatch):
    """实测：107 个 MAUDE 品牌名里只有 41 个与 UDI 完全相同，45 个只有前缀对得上。"""
    connection = sqlite3.connect(tmp_path / "radar.db")
    connection.executescript(
        """
        CREATE TABLE intel_event (event_type TEXT, title TEXT, extra_json TEXT, first_detected_at TEXT);
        CREATE TABLE observation (observation_id TEXT, source_record_id TEXT);
        CREATE TABLE observation_version (observation_id TEXT, payload TEXT);
        INSERT INTO observation VALUES ('o3', 'mdr:99999999');
        INSERT INTO observation_version VALUES ('o3', '{"brand_name": "640G Insulin Pump MMT-1712K"}');
        INSERT INTO intel_event VALUES ('safety_event', 'SomeCo MDR 99999999（Malfunction）',
            '{"mdr_report_key": "99999999"}', '2026-12-10T00:00:00+00:00');
        """
    )
    connection.commit()
    connection.close()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    assert _safety_events_in_ledger("640G Insulin Pump", "")[0] == 1


def test_a_short_first_word_does_not_pull_in_the_whole_table():
    from medradar.radar.pages import _brand_variants
    assert _brand_variants("GE") == set() or "ge" not in _brand_variants("GE")
    assert "med" not in _brand_variants("MEDLINE")
    assert "medline" in _brand_variants("MEDLINE")


def test_a_missing_ledger_returns_zero_rather_than_failing_the_page(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    assert _safety_events_in_ledger("Medtronic, Inc.", "Medtronic, Inc.") == (0, [])
