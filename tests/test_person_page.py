"""The person page: one expert, their trials, and the line each one came from.

Why this file exists
--------------------
The objective asks for "person nodes with edges located by NCT, server-rendered SVG, no JavaScript,
clickable". Three properties make that checkable rather than aspirational:

* every trial node carries the NCT number as its **label**, because a node that says "a study"
  cannot be walked back to the record;
* every node is an `<a href>`, so the picture works with scripts off and from the keyboard;
* an organisation filed in the name column gets **no picture at all**. A graph is an assertion, and
  drawing "Janssen-Ortho Inc. Clinical Trial" as a hub with spokes would assert that a company is an
  expert - the reading CONSTITUTION 3 forbids. The page says why and still lists the rows.

Measured 2026-12-05 to justify the shape: 92.5% of the 2,361 people appear in exactly one trial, so
a radial layout would draw a single dot with one spoke. Three columns keep the only structure that
exists.
"""

from __future__ import annotations

from medradar.radar.pages import person_page
from medradar.radar.person_svg import render_person_graph

TRIALS = [
    {"nct_id": "NCT04267848", "title": "A Study of X", "sponsor": "Medtronic",
     "role": "PRINCIPAL_INVESTIGATOR", "status": "COMPLETED", "phase": "NA",
     "start_date": "2020-01-05", "affiliation": ""},
    {"nct_id": "NCT03123822", "title": "B Study", "sponsor": "Medtronic",
     "role": "STUDY_CHAIR", "status": "RECRUITING", "phase": "NA",
     "start_date": "2019-03-11", "affiliation": ""},
    {"nct_id": "NCT04555161", "title": "C Study", "sponsor": "Zimmer Biomet",
     "role": "PRINCIPAL_INVESTIGATOR", "status": "ACTIVE", "phase": "NA",
     "start_date": "2021-08-02", "affiliation": ""},
]


def _data(**overrides):
    base = {"name": "Jean-Charles Le Huec, Prof.", "trials": TRIALS,
            "sponsors": ["Medtronic", "Zimmer Biomet"],
            "roles": ["PRINCIPAL_INVESTIGATOR", "STUDY_CHAIR"],
            "is_organisation": None, "gap": None, "found": True}
    base.update(overrides)
    return base


# --------------------------------------------------------------- the picture

def test_every_trial_node_is_labelled_with_its_nct():
    svg = render_person_graph("A Person", TRIALS)
    for trial in TRIALS:
        assert trial["nct_id"] in svg


def test_every_node_is_a_link_and_there_is_no_javascript():
    svg = render_person_graph("A Person", TRIALS)
    assert svg.count("<a href=") == len(TRIALS) + 2      # 3 trials + 2 distinct sponsors
    assert "<script" not in svg.lower()
    assert "onclick" not in svg.lower()
    assert "/trials?q=NCT04267848" in svg
    assert "/company?q=Medtronic" in svg


def test_sponsors_are_deduplicated():
    """Two Medtronic trials must not draw two Medtronic boxes."""
    svg = render_person_graph("A Person", TRIALS)
    boxes = svg.count('height="22" rx="4"')
    assert boxes == len(TRIALS) + 2                      # one per trial + one per distinct sponsor


def test_a_single_trial_still_renders():
    """92.5% of people are this case; it must not be an afterthought."""
    svg = render_person_graph("Shay Bess, MD", TRIALS[:1])
    assert svg.startswith("<svg") and svg.endswith("</svg>")
    assert "NCT04267848" in svg


def test_a_missing_sponsor_does_not_invent_one():
    svg = render_person_graph("X Y", [{"nct_id": "NCT00000001", "sponsor": "", "role": ""}])
    assert "NCT00000001" in svg
    assert "<a href=\"/company" not in svg


# --------------------------------------------------------------- the page

def test_an_expert_page_carries_the_picture_and_the_table():
    html = person_page(_data())
    assert 'class="person-graph"' in html
    assert "NCT04267848" in html
    assert "主要研究者" in html and "研究主席" in html


def test_an_organisation_gets_no_picture_but_keeps_its_rows():
    html = person_page(_data(name="Janssen-Ortho Inc. Clinical Trial",
                             is_organisation="organisation token 'inc'"))
    assert 'class="person-graph"' not in html, "a graph would assert a company is an expert"
    assert "机构名" in html
    assert "NCT04267848" in html, "the record is real even when the name is not a person"


def test_the_page_does_not_claim_employment_or_influence():
    html = person_page(_data())
    assert "不表示雇佣" in html or "不说明雇佣" in html


def test_no_trials_names_its_reason():
    html = person_page({"name": "Nobody", "trials": [], "gap": "no_trial_names_this_person"})
    assert "no_trial_names_this_person" in html
