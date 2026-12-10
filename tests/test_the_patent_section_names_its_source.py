"""Round 616: 页面的专利一节现在有两个来源，而它们不是同一件事。

`bulk_patent` 是美国注册表按受让人字符串匹配的样本（991 行，只有标题）。
EPO Publication Server 的观测是按公布文本上的申请人匹配（带 IPC、权利要求数、附图数），
且**同时包含申请公布 A1 和授权 B1**。

所以「12 件专利」在两种来源下意思不同，不加标签就是让读者按更强的那个理解。
"""

import sqlite3
from pathlib import Path

import pytest

from medradar.radar.device_view import DeviceRef, PatentHistory, patent_history_european
from medradar.radar.pages import _patent_source_line


def _ref(company: str = "Alcon Inc.", brand: str = "FARADrive") -> DeviceRef:
    return DeviceRef(device_key="k1", brand_name=brand, company_name=company,
                     di=None, version_or_model=None, catalog_number=None, labeler_duns=None,
                     product_codes=[], gmdn_name=None, publish_date=None, matched_by="test")


@pytest.fixture()
def ledger(tmp_path: Path) -> Path:
    """A ledger with just the columns this query touches, plus three EPO rows."""
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE observation (
        observation_id TEXT PRIMARY KEY, source TEXT, source_record_id TEXT,
        record_type TEXT, official_identifier TEXT, title TEXT,
        event_at TEXT, ingested_at TEXT, observation_status TEXT)""")
    rows = [
        ("EP4523656NWB1:Alcon Inc.", "EP4523656NWB1", "Alcon Inc. · EP4523656NWB1 · MODULAR INTRAOCULAR LENS DESIGNS", "2026-12-09"),
        ("EP4523700NWB1:Alcon Inc.", "EP4523700NWB1", "Alcon Inc. · EP4523700NWB1 · LENS INJECTOR", "2026-12-02"),
        ("EP4548881NWB1:Coloplast A/S", "EP4548881NWB1", "Coloplast A/S · EP4548881NWB1 · REAR-TIP EXTENDER", "2026-12-09"),
    ]
    for i, (rec, ident, title, when) in enumerate(rows):
        connection.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?)",
                           (f"id{i}", "epo_publication_server", rec, "patent_grant", ident, title,
                            when, "2026-12-10T00:00:00+00:00", "ACTIVE"))
    connection.commit()
    connection.close()
    return path


def test_a_company_with_european_publications_gets_them(ledger: Path):
    history = patent_history_european(_ref(), ledger_path=ledger)
    assert history is not None
    assert history.patents == 2
    assert history.organization == "Alcon Inc."
    assert history.method == "epo_publication_server"
    assert {item["patent_id"] for item in history.recent} == {"EP4523656NWB1", "EP4523700NWB1"}


def test_the_recent_rows_carry_the_key_the_page_table_reads(ledger: Path):
    """The patent table reads `patent_date`; a second source must not introduce a second field name."""
    history = patent_history_european(_ref(), ledger_path=ledger)
    assert history is not None
    assert all("patent_date" in item for item in history.recent)
    assert all("date" not in item for item in history.recent)


def test_newest_first(ledger: Path):
    history = patent_history_european(_ref(), ledger_path=ledger)
    assert history is not None
    dates = [item["patent_date"] for item in history.recent]
    assert dates == sorted(dates, reverse=True)


def test_a_company_absent_from_the_ledger_is_none_not_an_empty_history(ledger: Path):
    """None means 「this source has nothing to say」; the caller then falls back to the bulk tables.

    An empty `PatentHistory(patents=0)` would be indistinguishable from 「we looked and found none」,
    which is the overclaim this whole file exists to prevent.
    """
    assert patent_history_european(_ref(company="Nobody Ltd", brand="Nothing"), ledger_path=ledger) is None


def test_an_unreadable_ledger_is_none_not_a_claim(ledger: Path):
    assert patent_history_european(_ref(), ledger_path="/nonexistent/radar.db") is None


def test_a_ledger_with_no_epo_rows_is_none(tmp_path: Path):
    path = tmp_path / "empty.db"
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE observation (
        observation_id TEXT PRIMARY KEY, source TEXT, source_record_id TEXT,
        record_type TEXT, official_identifier TEXT, title TEXT,
        event_at TEXT, ingested_at TEXT, observation_status TEXT)""")
    connection.commit()
    connection.close()
    assert patent_history_european(_ref(), ledger_path=path) is None


# --------------------------------------------------------------------- the label
def test_the_source_line_names_the_european_server():
    line = _patent_source_line(
        PatentHistory(available=True, organization="Alcon Inc.", patents=2,
                      method="epo_publication_server"))
    assert "欧洲专利公布服务器" in line
    assert "已公开" in line and "已授权" in line, (
        "an A1 application is published, not granted; the count must not read as a grant count")


def test_the_source_line_stays_plain_for_the_us_registry():
    line = _patent_source_line(
        PatentHistory(available=True, organization="Medtronic", patents=12, method="assignee_exact"))
    # Round 663: the sentence also says the count is a sample.
    assert line.startswith("来源：专利数据库按受让人匹配。")
    assert "这是抽样" in line
    assert "欧洲" not in line


def test_the_source_line_does_not_invent_a_source_for_a_gap():
    line = _patent_source_line(PatentHistory(available=True, gap="patent_assignee_not_fetched"))
    # Round 663: the sentence also says the count is a sample.
    assert line.startswith("来源：专利数据库按受让人匹配。")
    assert "这是抽样" in line


# ------------------------------------------------------- the path attribute (regression)
def test_the_path_attribute_is_the_one_that_exists(ledger: Path):
    """Round 616 regression: `RadarPaths.ledger` is the property; `.ledger_path` does not exist.

    The broad `except Exception: return None` around the path lookup turned that AttributeError into
    「this source has nothing to say」, so every company returned None on the deployed box while the
    ledger plainly held their patents. A wrong attribute name must not be able to look like an empty
    table — which is why the default-path branch is exercised here through the real object.
    """
    from medradar.radar.paths import RadarPaths

    real = RadarPaths(ledger.parent)
    assert real.ledger == ledger, ".ledger resolves to <root>/radar.db"
    assert not hasattr(real, "ledger_path"), (
        ".ledger_path never existed; if it appears, revisit this deliberately rather than by renaming")


def test_a_default_path_lookup_still_finds_the_ledger(monkeypatch, ledger: Path):
    """With `MEDRADAR_RADAR_DIR` pointing at the fixture, no explicit path is needed."""
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(ledger.parent))
    history = patent_history_european(_ref())
    assert history is not None, (
        "the default path must reach the ledger; returning None here is what made every company look empty")
    assert history.patents == 2


# ------------------------------------------------- two sources side by side (round 617)
def test_both_sources_are_reported_not_one_of_them():
    """The US table answering must not discard the European answer.

    Measured 2026-12-10: `Alcon Inc.` had one European device publication in the ledger while
    `/device?query=Alcon` showed only 「来源：专利数据库按受让人匹配」— the European figure existed and no
    reader could reach it.
    """
    us = PatentHistory(available=True, organization="Alcon Inc.", patents=12, method="assignee_exact")
    epo = PatentHistory(available=True, organization="Alcon Inc.", patents=1,
                        method="epo_publication_server")
    us.european = epo
    assert us.patents == 12, "the US count is unchanged"
    assert us.european is not None and us.european.patents == 1, "and the European count is still there"
    payload = us.to_dict()
    assert payload["patents"] == 12
    assert payload["european"]["patents"] == 1
    assert payload["european"]["method"] == "epo_publication_server"


def test_the_two_counts_are_never_added():
    """`to_dict` keeps them apart; a merged total would describe neither source."""
    us = PatentHistory(available=True, organization="X", patents=12, method="assignee_exact")
    us.european = PatentHistory(available=True, organization="X", patents=1,
                                method="epo_publication_server")
    payload = us.to_dict()
    assert payload["patents"] != 13, "a granted US patent and a European application are not one number"


def test_the_source_line_names_both_when_both_answered():
    us = PatentHistory(available=True, organization="Alcon Inc.", patents=12, method="assignee_exact")
    us.european = PatentHistory(available=True, organization="Alcon Inc.", patents=1,
                                method="epo_publication_server")
    line = _patent_source_line(us)
    assert "两处" in line
    assert "不可相加" in line, "the reader must be told the two figures are not a total"


def test_the_european_card_says_published_not_granted():
    from medradar.radar.pages import _patent_card

    epo = PatentHistory(available=True, organization="Alcon Inc.", patents=1,
                        method="epo_publication_server",
                        recent=[{"patent_id": "EP4523656NWB1", "title": "MODULAR IOL",
                                 "patent_date": "2026-12-09"}])
    html = _patent_card(epo)
    assert "欧洲公开" in html
    assert "申请人「Alcon Inc.」" in html
    assert "受让人" not in html, "the EPO row is keyed by the applicant as printed, not by an assignee"
    assert "EP4523656NWB1" in html


def test_the_us_card_keeps_the_assignee_wording():
    from medradar.radar.pages import _patent_card

    us = PatentHistory(available=True, organization="Medtronic", patents=12, method="assignee_exact",
                       recent=[{"patent_id": "US123", "title": "LEAD", "patent_date": "2025-01-02"}])
    html = _patent_card(us)
    assert "受让人「Medtronic」" in html
    assert "欧洲" not in html


# ------------------------------------------- near misses: a different string, not a different fact (round 618)
def test_an_absent_name_is_none_when_no_near_miss_exists(ledger: Path):
    """No match and no name coincidence: None, so the caller falls back to the old behaviour."""
    assert patent_history_european(_ref(company="Nobody Ltd", brand="Nothing"), ledger_path=ledger) is None


def test_a_near_miss_is_reported_rather_than_looking_like_absence(tmp_path: Path):
    """Round 618. The register and the EPO print different names for the same group.

    Measured 2026-12-10: UDI says `Boston Scientific Corporation`, the EPO prints
    `Boston Scientific Scimed, Inc.`. An exact query returns nothing, and before this the page showed no
    European row — which reads as 「this company has no European publications」, the one claim we may not
    make without looking.
    """
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE observation (
        observation_id TEXT PRIMARY KEY, source TEXT, source_record_id TEXT,
        record_type TEXT, official_identifier TEXT, title TEXT,
        event_at TEXT, ingested_at TEXT, observation_status TEXT)""")
    connection.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?)",
                       ("id0", "epo_publication_server", "EP4582029NWB1:Boston Scientific Scimed, Inc.",
                        "patent_grant", "EP4582029NWB1", "MODULAR VALVE", "2026-12-09",
                        "2026-12-10T00:00:00+00:00", "ACTIVE"))
    connection.commit()
    connection.close()

    history = patent_history_european(_ref(company="Boston Scientific Corporation", brand="FARADrive"),
                                     ledger_path=path)
    assert history is not None, "a name coincidence must not be silent"
    assert history.patents == 0, "we did not count them — no evidence they are the same legal entity"
    assert history.near_misses == ["Boston Scientific Scimed, Inc."]
    assert history.gap, "patents=0 with a gap, so the caller cannot read this as an answer"
    assert history.to_dict()["near_misses"] == ["Boston Scientific Scimed, Inc."]


def test_a_short_first_word_does_not_sweep_the_register(tmp_path: Path):
    """A three-letter token would match half the register; the helper requires four characters.

    `XYZ` is three, so it is not used as a probe and no near miss is reported. `ACME` would be four and would
    match — which is why this test uses a three-letter name rather than asserting that four is too short.
    """
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE observation (
        observation_id TEXT PRIMARY KEY, source TEXT, source_record_id TEXT,
        record_type TEXT, official_identifier TEXT, title TEXT,
        event_at TEXT, ingested_at TEXT, observation_status TEXT)""")
    connection.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?)",
                       ("id0", "epo_publication_server", "EP1:XYZ Medical Ltd",
                        "patent_grant", "EP1", "T", "2026-12-09", "2026-12-10T00:00:00+00:00", "ACTIVE"))
    connection.commit()
    connection.close()
    history = patent_history_european(_ref(company="XYZ Corporation", brand="Q"), ledger_path=path)
    assert history is None, (
        "a three-letter token must not be used as a probe, so with no exact match there is nothing to report")


def test_a_four_letter_first_word_is_used(tmp_path: Path):
    """The other side of the same boundary: four characters is enough to be worth reporting."""
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE observation (
        observation_id TEXT PRIMARY KEY, source TEXT, source_record_id TEXT,
        record_type TEXT, official_identifier TEXT, title TEXT,
        event_at TEXT, ingested_at TEXT, observation_status TEXT)""")
    connection.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?)",
                       ("id0", "epo_publication_server", "EP1:ACME Medical Ltd",
                        "patent_grant", "EP1", "T", "2026-12-09", "2026-12-10T00:00:00+00:00", "ACTIVE"))
    connection.commit()
    connection.close()
    history = patent_history_european(_ref(company="ACME Corporation", brand="Q"), ledger_path=path)
    assert history is not None
    assert history.near_misses == ["ACME Medical Ltd"]
