"""A deploy lands code before data, and no page may 500 in between.

Why this file exists
--------------------
The deployment plan runs in an order: code first, then `import_officials.py`, then `import_pma.py`,
then a restart. Between the first step and the second there is a window where the new pages exist and
their tables do not - and a page that raises there turns a routine deploy into an outage on exactly
the pages the deploy was meant to improve.

Measured 2026-12-05 with a store that has neither table:

    _person_data(store, "Shay Bess, MD")   -> found=False, gap=officials_not_imported
    company_page(...)                      -> 14,949 bytes, both gaps shown
    render_technology_map(None, None)      -> "" (the picture is absent, the page is not)

So the order is safe. These tests keep it safe: each new surface is exercised against a store that is
missing what it wants, and asserted to produce a stated gap rather than an exception.

The distinction the site already draws, and which these tests preserve: "not imported yet" is a fact
about our progress, "no row for this name" is a fact about the data. A deploy in progress must show
the first, never the second and never a traceback.
"""

from __future__ import annotations

import sqlite3

import pytest

from medradar.radar.map_svg import render_technology_map
from medradar.radar.pages import _person_data, company_page


class _Store:
    """A store with exactly the tables it was given - what a half-deployed box looks like."""

    def __init__(self, *ddl: str) -> None:
        self.conn = sqlite3.connect(":memory:")
        for statement in ddl:
            self.conn.execute(statement)


# ------------------------------------------------------------------ /person

def test_person_data_without_the_table_states_a_gap():
    data = _person_data(_Store(), "Shay Bess, MD")
    assert data["found"] is False
    assert data["gap"] == "officials_not_imported"
    assert data["trials"] == []


def test_person_data_with_an_empty_table_states_a_different_gap():
    """An empty table means we searched; a missing table means we have not imported."""
    store = _Store(
        "CREATE TABLE trial_official (nct_id TEXT, person TEXT, role TEXT, affiliation TEXT)",
        "CREATE TABLE trial (nct_id TEXT, title TEXT, lead_sponsor TEXT, status TEXT,"
        " phase TEXT, start_date TEXT)",
    )
    data = _person_data(store, "Shay Bess, MD")
    assert data["found"] is False
    assert data["gap"] == "no_trial_names_this_person"


def test_person_data_survives_a_table_with_the_wrong_columns():
    """A schema change without the code change is a state, and the page says which."""
    store = _Store("CREATE TABLE trial_official (only_one_column TEXT)")
    data = _person_data(store, "Anyone")
    assert data["found"] is False
    assert data["gap"] in ("officials_table_unreadable", "no_trial_names_this_person")


# ---------------------------------------------------------------- /company

def test_company_page_renders_with_both_new_tables_missing():
    data = {"found": True, "company_name": "X",
            "pma": {"count": 0, "recent": [], "method": None}, "pma_gap": "pma_not_imported",
            "officials": [], "official_gap": "officials_not_imported"}
    html = company_page(data=data)
    # Round 392 moved the 16 KB stylesheet out of every page body into a cacheable `/static/app.css`, so byte count
    # stopped meaning "a real page": this one is now ~4 KB and perfectly correct. Assert the structure instead - a
    # page has a doctype, a body and the site footer, and an error page that lost them is what the size was guarding.
    assert html.startswith("<!doctype html>"), "the page must still be a page"
    assert "<body>" in html and "</html>" in html
    assert "每条结论都标了出处" in html, "the footer is part of the page"
    assert "pma_not_imported" in html
    assert "officials_not_imported" in html
    assert "Traceback" not in html


# --------------------------------------------------------------------- /map

def test_the_map_renderer_returns_nothing_rather_than_raising_on_an_old_payload():
    """A payload that predates `topic_links` still draws nodes; one with no topics draws nothing."""
    topics = [{"id": "orthopedic", "documents": 1435239, "family": "orthopedics",
               "label": "Orthopedic"}]
    svg = render_technology_map(topics, None)
    assert svg.startswith("<svg")
    assert "orthopedic" in svg

    empty = render_technology_map(None, None)
    assert empty == "", "an empty string lets the caller omit the picture without a branch"


@pytest.mark.parametrize("payload", [{}, {"topic_links": []}])
def test_a_payload_without_topics_is_not_an_error(payload):
    assert render_technology_map(payload.get("topics"), payload.get("topic_links")) == ""
