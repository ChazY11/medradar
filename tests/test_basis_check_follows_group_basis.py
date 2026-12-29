"""Round 44: basis_check must compare the page against the store on the page's CURRENT basis.

Two stale duplicates in the checker had produced 14 page-vs-store "mismatches" that were not product defects:

* `basis_check.GROUPS["强生"]` lacked `%ABIOMED%` and `%SHOCKWAVE%`, which PHASE II (2026-12-23) added to
  `medradar.radar.groups.GROUPS`.  The store side then said 21 names / 42,430 devices / 187,953 failures while the
  page (on the current group definition) said 23 / 42,605 / 195,087; the per-entity averages and the CSV export
  followed the same stale basis.
* The /answer?q=Medtronic trial block still used `title LIKE ... OR lead_sponsor LIKE ...`.  The page has
  counted on the Scholar-expanded basis (title / lead_sponsor / interventions / query_key over Medtronic and 美敦力)
  since answer.py started calling scholar_terms.expand_query: 1,686 studies / 1,848 rows / 162 merged, not
  964 / 1,105 / 141.

These tests pin the checker to the same definitions the page uses and exercise the expanded count on a fixture.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for entry in (str(ROOT), str(ROOT / "tools")):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import basis_check  # noqa: E402
from medradar.radar.groups import GROUPS as PAGE_GROUPS  # noqa: E402


def test_basis_check_patterns_and_trial_keys_match_the_page_group_definitions():
    page = {group.label: group for group in PAGE_GROUPS}
    for name, patterns in basis_check.GROUPS.items():
        group = page[name]
        assert not group.entity_excludes, name  # _store_numbers has no exclude clause; fail loudly if one is added
        assert tuple(patterns) == tuple(group.entity_patterns), name
        assert tuple(basis_check.TRIAL_KEYS[name]) == tuple(group.query_keys), name
    # The two acquisitions that were missing are explicitly on both sides, not just equal by accident.
    assert "%ABIOMED%" in basis_check.GROUPS["强生"] and "%SHOCKWAVE%" in basis_check.GROUPS["强生"]


def test_answer_trial_counts_uses_scholar_expansion_not_the_old_two_column_predicate():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE trial (nct_id TEXT, query_key TEXT, title TEXT, lead_sponsor TEXT, interventions TEXT)")
    conn.executemany("INSERT INTO trial VALUES (?,?,?,?,?)", [
        ("NCT1", "OTHER", "x", "Medtronic", ""),          # sponsor hit, stored twice -> 2 rows / 1 study
        ("NCT1", "OTHER", "duplicate row", "Medtronic", ""),
        ("NCT2", "MEDTRONIC", "x", "Other", ""),           # query_key hit only
        ("NCT3", "OTHER", "x", "Other", "美敦力"),          # intervention hit through the Chinese expansion term
        ("NCT4", "OTHER", "unrelated", "Other", ""),       # no hit
    ])
    assert basis_check._answer_trial_counts(conn) == (3, 4)
    # The old predicate sees only the two sponsor rows; the test would fail if the checker reverted to it.
    old = conn.execute("SELECT COUNT(DISTINCT nct_id), COUNT(*) FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?",
                       ("%MEDTRONIC%", "%MEDTRONIC%")).fetchone()
    assert tuple(old) == (1, 2)


def test_answer_trial_counts_falls_back_when_the_interventions_column_is_absent():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE trial (nct_id TEXT, query_key TEXT, title TEXT, lead_sponsor TEXT)")
    conn.execute("INSERT INTO trial VALUES ('NCT1', 'MEDTRONIC', 't', 'Medtronic')")
    assert basis_check._answer_trial_counts(conn) == (1, 1)
