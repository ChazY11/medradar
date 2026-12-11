"""R27: the proxy test for `tools/ops/event_integrity.py`, on the four cases that decide it.

The predicate answers one question: **does the title name the entity the row says it is about?**
It is deliberately conservative, because the two ways to be wrong are not symmetric:

* too strict -> `BOSTON SCIENTIFIC CORP` vs `Boston Scientific` gets flagged for a suffix (false alarm on
  1,856 good rows);
* too loose -> `UNIVERSITY OF PITTSBURGH 获 NIH 资助` with subject `AxoGen` passes, and a corrupted row keeps
  feeding counts and correlation.

Measured on production 2026-12-11: 8 of 1,956 events (0.4%) fail it - 5 in sec_edgar, 3 in news_prnews_health.
Every one of the five SEC rows has `updated_at` later than `first_detected_at`, which is the fingerprint of an
in-place UPDATE: `event_id` is derived from (type, date, parties), so rewriting the parties leaves the title
describing a different event.
"""

from __future__ import annotations

from tools.ops.event_integrity import COVERAGE, title_names_a_subject


def test_a_legal_suffix_is_not_a_mismatch():
    entities = [{"role": "subject", "name": "BOSTON SCIENTIFIC CORP"}]
    assert title_names_a_subject("Boston Scientific · 8-K item 2.02,9.01", entities)


def test_an_abbreviated_subject_is_still_named():
    assert title_names_a_subject("Medtronic MiniMed 获批", [{"role": "subject", "name": "Medtronic"}])


def test_a_title_about_a_university_is_not_about_the_company_in_the_entities():
    """The real row: ev_715bdaa8e7289d911c86ffd5 carries a Pitt grant title and AxoGen as subject."""
    entities = [{"role": "subject", "name": "AxoGen"}]
    assert not title_names_a_subject(
        "UNIVERSITY OF PITTSBURGH AT PITTSBURGH 获 National Institute on Drug Abuse 资助", entities)


def test_two_companies_that_are_not_the_same_company():
    """ev_f618b9e78afe4125f1f40a0a: a Tactile Systems filing whose subject is Medtronic plc."""
    assert not title_names_a_subject("Tactile Systems · 8-K item 2.02,7.01,9.01",
                                     [{"role": "subject", "name": "Medtronic plc"}])


def test_a_row_without_a_subject_is_not_judged_here():
    """No subject means nothing to contradict - other checks cover that case, and this one must not invent one."""
    assert title_names_a_subject("Tactile Systems 完成收购 LymphaTech", [])


def test_the_threshold_is_a_named_constant_so_it_can_be_argued_about():
    assert 0.5 <= COVERAGE <= 0.8
