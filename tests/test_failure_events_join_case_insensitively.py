"""Failure events are matched case-insensitively, because the two tables spell names differently.

Round 269. `maude_code_scope.company_key` and `udi_company.company_name` are two vocabularies, and the
deployed code joined them with `=`. Measured on the production store, the exact match drops a third of the
events on the ten largest groups:

    group          exact match   case-insensitive   dropped
    美敦力            196,188          277,123        80,935
    强生              135,354          187,953        52,599
    波士顿科学          80,354           82,777         2,423
    捷迈邦美          111,711          266,174       154,463
    史赛克            115,156          175,282        60,126
    碧迪               66,179          150,539        84,360
    雅培               23,665           34,171        10,506
    西门子医疗           11,994           35,547        23,553
    百特               27,087           30,628         3,541
    GE 医疗            51,931          115,766        63,835

    all ten          819,619        1,355,960       536,341   = 40%

Three entities on the Medtronic page alone had no exact hit at all - `Covidien LP` (whose key is
`COVIDIEN LP`, carrying **78,101** events), `Medtronic Care Management Services, LLC`, and
`Medtronic CryoCath LP`.

**The reason this went unnoticed is the interesting part.** Round 242 checked the number by adding up the
per-entity column and comparing: 196,188 either way, so it was declared correct. Both sides ran through the
same defective join, so agreeing with itself proved nothing - a self-consistency check cannot find a defect
that is upstream of both numbers it compares.
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402


def test_failures_joins_case_insensitively():
    source = inspect.getsource(groups._failures)
    assert "UPPER(company_key) IN" in source, (
        "the failure join is comparing case again - the register spells \"Covidien LP\" where the "
        "materialised table holds \"COVIDIEN LP\", and that one entity carries 78,101 events")
    assert "company_key IN ({marks})" not in source, "the exact-name join is back"


def test_the_docstring_keeps_the_numbers_it_was_found_with():
    doc = groups._failures.__doc__ or ""
    for number in ("196,188", "277,123", "80,935", "78,101"):
        assert number in doc, number


def test_summary_carries_failures_and_coverage():
    source = inspect.getsource(groups.summary)
    assert '"failures": _failures(store, entities)' in source
    assert '"clearance_coverage": clearance_coverage(store)' in source


def test_for_entity_finds_the_group_from_a_legal_name():
    """Round 70: a reader who lands on a legal entity must have a way up to its group."""
    group = groups.for_entity("MEDTRONIC SOFAMOR DANEK, INC.")
    assert group is not None and "美敦力" in group.key
    assert groups.for_entity("") is None
    assert groups.for_entity("SOME UNRELATED LABELER LLC") is None


def test_clearance_coverage_states_the_slice():
    """A group with 0 clearances means "not in the slice", and the slice has to be printable."""
    source = inspect.getsource(groups.clearance_coverage)
    assert "udi_premarket" in source and "udi_company" in source
    doc = groups.clearance_coverage.__doc__ or ""
    assert "20,112" in doc and "5,634" in doc and "1,704" in doc and "12,537" in doc
