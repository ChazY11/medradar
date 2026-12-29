"""The PMA section must show the approvals, and never imply a match it does not have.

Why this file exists
--------------------
`pma_approval` is the only source of high-risk device approvals in the store (57,478 rows,
measured 2026-12-05), and it joins to a company by **name only** - openFDA's PMA rows carry no
DUNS, so there is nothing to join on the way `clearances` joins through `udi_labeler_duns`.

That makes two things load-bearing, and both are what a reader would get wrong:

* a match on the first distinctive word ("Zimmer" -> "Zimmer Biomet", "Zimmer, Inc.") is a group
  total, not this legal entity's, and the page must say so or the number reads as exact;
* an empty result is a fact about the data - the table is a full pull, not a per-query harvest -
  but it can also mean this company is filed under another spelling, and the wording has to leave
  both open rather than declare absence.

Written after the officials section taught the same lesson the hard way: a page that shows nothing
without a reason reads as "this company has none".
"""

from __future__ import annotations

import pytest

from medradar.radar.pages import company_page, compare_page

ROWS = [
    {"pma_number": "P030036", "supplement": "S163", "trade_name": "SelectSecure Lead",
     "decision_date": "2026-11-20", "committee": "Cardiovascular"},
    {"pma_number": "P960009", "supplement": "S549",
     "trade_name": "Activa Deep Brain Stimulation Therapy System",
     "decision_date": "2026-11-13", "committee": "Neurology"},
]


def _page(pma=None, gap=None) -> str:
    return company_page(data={"found": True, "company_name": "Medtronic",
                              "pma": pma or {"count": 0, "recent": [], "method": None},
                              "pma_gap": gap})


def test_the_section_renders_with_its_heading():
    html = _page({"count": 12971, "method": "exact", "applicant": "Medtronic", "recent": ROWS})
    assert "1b · 高风险批准（PMA）" in html


def test_each_row_carries_its_pma_number_and_supplement():
    html = _page({"count": 12971, "method": "exact", "applicant": "Medtronic", "recent": ROWS})
    assert "P030036" in html and "S163" in html
    assert "SelectSecure Lead" in html
    assert "2026-11-20" in html


def test_an_exact_match_still_says_it_is_a_name_not_an_entity():
    """PMA has no DUNS. Saying "exact" without that caveat would overstate the join."""
    html = _page({"count": 12971, "method": "exact", "applicant": "Medtronic", "recent": ROWS})
    assert "没有 DUNS" in html
    assert "名称对上，不是法人实体对上" in html


def test_a_group_match_is_labeled_as_a_group_total():
    html = _page({"count": 161, "method": "first-word", "applicant": "Zimmer", "recent": ROWS})
    assert "不是这一个实体的精确统计" in html


@pytest.mark.parametrize("code", ["pma_not_imported", "no_pma_for_this_applicant",
                                  "pma_table_unreadable"])
def test_each_empty_state_names_its_own_reason(code):
    html = _page({"count": 0, "recent": [], "method": None}, gap=code)
    assert code in html
    assert "没有数据，原因" in html


def test_an_empty_result_does_not_declare_absence():
    """The table is a full pull, but a company may still be filed under another spelling."""
    html = _page({"count": 0, "recent": [], "method": None}, gap="no_pma_for_this_applicant")
    assert "另一个名称写法" in html

# --------------------------------------------------------- the share, computed

def _company(**pma_overrides):
    pma = {"count": 12971, "method": "exact", "applicant": "Medtronic",
           "library_total": 1733, "share": 22.6, "recent": []}
    pma.update(pma_overrides)
    return {"found": True, "company_name": "Medtronic", "pma": pma, "pma_gap": None,
            "officials": [], "official_gap": "officials_not_imported"}


def test_the_share_is_stated_as_a_share_of_something():
    """22.6% is 12,971 / 57,478 and appears in no row, so the sentence names its denominator."""
    html = company_page(data=_company())
    assert "22.6%" in html
    assert "1,733" in html
    assert "全库" in html


def test_the_page_makes_no_claim_about_rank():
    """It knows this company's count and the library total - not what anyone else holds."""
    html = company_page(data=_company())
    for word in ("最大", "第一", "领先", "最多"):
        assert word not in html, "the page must not rank a company it has not compared"


def test_no_pma_means_no_share_sentence():
    data = {"found": True, "company_name": "X",
            "pma": {"count": 0, "recent": [], "method": None},
            "pma_gap": None, "officials": [], "official_gap": "officials_not_imported"}
    html = company_page(data=data)
    assert "22.6%" not in html
    assert "全库" not in html


def test_the_share_is_computed_not_typed():
    """The figure has to come from the same function a generated sentence would face."""
    from medradar.radar.voice import share

    assert share(12971, 57478) == 22.6
    assert share(6813, 57478) == 11.9
    assert share(160, 57478) == 0.3

# ------------------------------------------------- /compare carries the row too

def _pair(**second):
    first = {"found": True, "company_name": "Medtronic", "query": "Medtronic",
             "devices": 12971, "clearances": 100, "failures": 50, "trials": 90,
             "patents": 10, "papers": 200,
             "pma": {"count": 99, "library_total": 1733}, "pma_gap": None}
    other = {"found": True, "company_name": "Zimmer", "query": "Zimmer",
             "devices": 160, "clearances": 20, "failures": 10, "trials": 30,
             "patents": 3, "papers": 40,
             "pma": {"count": 6, "library_total": 1733}, "pma_gap": None}
    other.update(second)
    return [first, other]


def test_compare_shows_the_pma_row():
    html = compare_page(companies=_pair())
    assert "高风险批准" in html
    assert ">99<" in html and ">6<" in html


def test_compare_does_not_print_an_unread_pma_as_zero():
    """A company whose PMA table could not be read was not measured, so it is not a 0 to compare."""
    html = compare_page(companies=_pair(pma={}, pma_gap="pma_table_unreadable"))
    assert "未测到" in html
    assert ">0<" not in html


def test_pma_distinctive_token_skips_city_and_legal_words():
    from medradar.radar.pages import _pma_distinctive_token
    assert _pma_distinctive_token("Shenzhen Comen Medical Instruments Co., Ltd.") == "COMEN"
    assert _pma_distinctive_token("OrbusNeich Medical (Shenzhen) Co., Ltd.") == "ORBUSNEICH"
    assert _pma_distinctive_token("Zimmer Biomet") == "ZIMMER"
    assert _pma_distinctive_token("Medtronic") == "MEDTRONIC"
    assert _pma_distinctive_token("B. Braun Melsungen AG") == "BRAUN"
    assert _pma_distinctive_token("Shenzhen Medical Co., Ltd.") == ""


def test_a_city_word_cannot_be_the_pma_group_match():
    """P0 2026-12-29: Shenzhen Comen must never match OrbusNeich (Shenzhen) P200041 on the city word."""
    html = _page({"count": 2, "method": "distinctive-word", "applicant": "COMEN", "recent": ROWS})
    assert "不是这一个实体的精确统计" in html
    from medradar.radar.pages import _pma_distinctive_token
    assert _pma_distinctive_token("Shenzhen Comen Medical Instruments Co., Ltd.") != "SHENZHEN"


def test_company_510k_linkage_matches_normalised_applicant_only(tmp_path, monkeypatch):
    """P0 2026-12-29: K250854 belongs to Shenzhen Comen Medical Instruments (radar 510(k) observation) while
    udi_premarket has no row; a Shenzhen-prefixed other applicant (OrbusNeich) must not match."""
    import json, sqlite3
    con = sqlite3.connect(tmp_path / "radar.db")
    con.execute("CREATE TABLE observation (observation_id TEXT, source TEXT, source_record_id TEXT, official_identifier TEXT, source_url TEXT, latest_version_id TEXT)")
    con.execute("CREATE TABLE observation_version (version_id TEXT, payload TEXT)")
    rows = [
        ("K250854", "Shenzhen Comen Medical Instruments Co.,Ltd", "Multi-parameter Patient Monitor (N10); (N12); (N15)"),
        ("K191106", "Shenzhen Comen Medical Instruments Co.,Ltd", "C50 and C80 Multi-parameter Patient Monitor"),
        ("P200041X", "OrbusNeich Medical (Shenzhen) Co., Ltd.", "Scoreflex NC Scoring PTCA Catheter"),
    ]
    for i, (k, applicant, device) in enumerate(rows):
        payload = json.dumps({"k_number": k, "applicant": applicant, "device_name": device, "decision_date": "2025-12-17", "product_code": "MHX"})
        con.execute("INSERT INTO observation VALUES (?,?,?,?,?,?)", (f"o{i}", "openfda_device", f"510k:{k}", k, "https://example.test", f"v{i}"))
        con.execute("INSERT INTO observation_version VALUES (?,?)", (f"v{i}", payload))
    con.commit(); con.close()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    from medradar.radar import pages as P
    P._RADAR_510K_CACHE["index"] = None
    got = P._company_510k("Shenzhen Comen Medical Instruments Co., Ltd.")
    assert set(got) == {"K250854", "K191106"}
    assert "P200041X" not in got
    assert P._company_510k("OrbusNeich Medical (Shenzhen) Co., Ltd.") == {"P200041X": got.get("P200041X") or P._company_510k("OrbusNeich Medical (Shenzhen) Co., Ltd.")["P200041X"]}


def test_company_page_renders_510k_block():
    html = company_page(data={"found": True, "company_name": "Shenzhen Comen Medical Instruments Co., Ltd.",
                              "k510_count": 2, "k510_recent": [
                                  {"k_number": "K250854", "device_name": "Multi-parameter Patient Monitor", "decision_date": "2025-12-17", "product_code": "MHX"}],
                              "pma": {"count": 0, "recent": [], "method": None}, "pma_gap": "no_pma_for_this_applicant"})
    assert "1c · 510(k) 批文" in html and "K250854" in html and "规范化后完全一致" in html
