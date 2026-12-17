"""R25: an event has to say which record it is about - and the coverage number has to be re-measurable.

The measurement that produced this round was wrong twice before it was right:

    my key list v1 (k_number, p_number, di)         309 / 1,956 = 15.8%   "the pipeline has no identity"
    + keys parsed out of titles                   1,233 / 1,956 = 63.0%
    the keys the sources actually write           1,827 / 1,956 = 93.4%   <- the real number

The sources had been writing `pma_number`, `recall_number`, `mdr_report_key`, `accession`, `project_num`,
`announcement_id`, `news_id` all along. So the tests below pin the **contract** (a known extra_json yields a known
kind and a lookup URL) rather than a percentage that will drift.
"""

from __future__ import annotations

import json

from medradar.radar.identity import IDENTITY_KEYS, identity_of


def _identity(extra: dict, source: str = "openfda_510k") -> dict:
    return identity_of(json.dumps(extra), source)


def test_each_source_key_maps_to_its_kind():
    cases = {
        "k_number": "510k",
        "pma_number": "pma",
        "recall_number": "recall",
        "mdr_report_key": "mdr",
        "patent_id": "patent",
        "project_num": "nih_project",
        "accession": "sec_accession",
        "announcement_id": "cninfo",
        "news_id": "news",
        "company_key": "company",
        "contract_id": "contract",
        "document_number": "document",
        "notice_id": "notice",
    }
    assert set(cases) == {key for key, _ in IDENTITY_KEYS}, "every key needs a kind and none may be orphaned"
    for key, kind in cases.items():
        got = _identity(key and {key: "X-1"})
        assert got["kind"] == kind, (key, got)
        assert got["value"] == "X-1"


def test_a_lookup_url_is_built_and_points_at_the_register():
    assert _identity({"k_number": "K261022"})["url"].startswith("https://www.accessdata.fda.gov/")
    assert "K261022" in _identity({"k_number": "K261022"})["url"]
    assert _identity({"patent_id": "11894567"})["url"] == "https://patents.google.com/patent/US11894567"
    assert "mdrfoi__id=51065430" in _identity({"mdr_report_key": "51065430"})["url"]


def test_a_media_source_without_a_number_is_named_not_counted_as_a_failure():
    """Press releases have no identifier by nature; calling that a gap sends someone to fix a non-problem."""
    got = _identity({}, "news_medtechdive")
    assert got["kind"] == "media" and got["value"] == ""
    assert got["url"] == ""


def test_a_non_media_source_without_a_number_is_marked_unknown():
    got = _identity({}, "sec_edgar")
    assert got["kind"] == "none"


def test_the_first_matching_key_wins_so_the_payload_is_stable():
    """A 510(k) event can carry both a K and a PMA number; the order in IDENTITY_KEYS decides, not dict order."""
    got = _identity({"pma_number": "P160054", "k_number": "K261022"})
    assert got["kind"] == "510k", "K comes first in IDENTITY_KEYS; the payload must not vary between calls"


def test_a_pma_supplement_keeps_its_supplement_in_the_event_identity_and_url():
    got = _identity({"pma_number": "P250011", "supplement_number": "S005"}, "openfda_pma")
    assert got["kind"] == "pma"
    assert got["value"] == "P250011S005"
    assert got["url"].endswith("pma.cfm?id=P250011S005")
    plain = _identity({"pma_number": "P250011"}, "openfda_pma")
    assert plain["value"] == "P250011"
    assert plain["url"].endswith("pma.cfm?id=P250011")


def test_a_pma_already_carrying_the_supplement_is_not_doubled():
    got = _identity({"pma_number": "P250011:S005", "supplement_number": "S005"}, "openfda_pma")
    assert got["value"] == "P250011S005"
    assert got["url"].endswith("pma.cfm?id=P250011S005")
    got2 = _identity({"pma_number": "P250011S005", "supplement_number": "S005"}, "openfda_pma")
    assert got2["value"] == "P250011S005"


def test_a_colon_or_slash_pma_without_supplement_number_keeps_the_supplement():
    for raw in ("P250011:S005", "P250011/S005", "P250011:005"):
        got = _identity({"pma_number": raw}, "openfda_pma")
        assert got["value"] == "P250011S005", (raw, got)
        assert got["url"].endswith("pma.cfm?id=P250011S005"), got


def test_s000_pma_supplement_is_the_parent_not_a_suffix():
    for extra in ({"pma_number": "P250011:S000"},
                  {"pma_number": "P250011", "supplement_number": "S000"},
                  {"pma_number": "P250011", "supplement_number": "0"}):
        got = _identity(extra, "openfda_pma")
        assert got["value"] == "P250011", (extra, got)
        assert got["url"].endswith("pma.cfm?id=P250011"), got
