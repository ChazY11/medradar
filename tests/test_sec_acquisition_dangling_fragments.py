"""R193 production replay: stop prepositional/narrative fragments as deal parties.

Two grammar defects remained after PR2367 (which separately fixed cash consideration
tails such as Intelerad "for approximately $ 2"):

* Lantheus' acquired-from sentences named the seller in a leading "from ..." phrase;
  that phrase is not the asset or company acquired. A separate narrow path now recovers
  the explicit "global rights to RM2" asset while the seller phrase remains rejected.
* A GKE paragraph captured the section heading + pronoun as an acquirer
  ("Acquisition We") and the fiscal period-end as the deal date. That malformed event
  must not be published; the later explicitly dated "effective ..., we acquired ..."
  clause is a real acquisition and is recovered by the separate filer path.

Measured production summaries are kept verbatim below. These are precision guards only;
the raw evidence/quote is retained and no historical rows are mutated by extraction.
"""
from medradar.intelligence.events.extract import (
    _is_non_entity_target,
    _looks_like_prose,
    extract_acquisitions,
)


def _extract(text, acquirer="GE HealthCare"):
    return extract_acquisitions(
        text,
        acquirer_name=acquirer,
        source_url="https://www.sec.gov/Archives/edgar/x.htm",
        source_type="sec_10q",
        published_at="2026-12-30",
    )


def test_prepositional_seller_phrase_is_not_a_target_but_explicit_rights_asset_is_recovered():
    first = (
        "RM2 Asset Purchase On July 3, 2024, the Company acquired from Life Molecular Imaging "
        "(now known as Lantheus Biosciences) th e global rights to RM2, a gastrin-releasing "
        "peptide receptor-targeting agent."
    )
    second = (
        "RM2 Asset Purchase On July 3, 2024, the Company acquired from Lantheus Biosciences "
        "th e global rights to RM2, a gastrin-releasing peptide receptor-targeting agent."
    )
    for summary in (first, second):
        events = _extract(summary, "Lantheus")
        assert len(events) == 1
        event = events[0]
        assert event.title == "Lantheus 收购 RM2"
        assert event.event_date == "2024-07-03"
        assert event.status == "completed"
        assert [(e.role, e.name) for e in event.entities] == [("acquirer", "Lantheus"), ("target", "RM2")]
        assert event.entities[1].raw == "global rights to RM2"
        assert all("Life Molecular Imaging" not in e.name and "Lantheus Biosciences" not in e.name
                   for e in event.entities)
    assert _is_non_entity_target("from Life Molecular Imaging") is True
    assert _is_non_entity_target("by the Company") is True
    assert _is_non_entity_target("Fromage Medical Ltd") is False


def test_narrative_heading_and_pronoun_do_not_become_an_acquirer_as_real_clause_is_recovered():
    summary = (
        "We generate Calibration Solutions sales through our direct sales personnel and through independent distributors. "
        "Corporate and Other Corporate and other consists of unallocated corporate expenses and other business activities. "
        "Other Matters Relating to Our Business as a Whole Acquisitions Year ended March 31, 2024 Acquisition We acquired "
        "100% of the outstanding shares of GKE GmbH and SAL GmbH on October 16, 2023, and effective December 31, 2023, "
        "we acquired 100% of the outstanding shares of Beijing GKE Science & Technology Co."
    )
    events = _extract(summary, "GKE")
    assert len(events) == 2
    first, event = events
    assert first.title == "GKE 收购 100% GKE GmbH and SAL GmbH"
    assert first.event_date == "2023-10-16"
    assert first.status == "completed"
    assert first.entities[0].name == "GKE"
    assert first.entities[1].name == "GKE GmbH and SAL GmbH"
    assert event.title == "GKE 收购 100% Beijing GKE Science & Technology Co"
    assert event.event_date == "2023-12-31"
    assert event.status == "completed"
    assert event.entities[0].name == "GKE"
    assert event.entities[1].name == "Beijing GKE Science & Technology Co"
    assert all("Acquisition We" not in item.title for item in events)
    assert [item.event_date for item in events] == ["2023-10-16", "2023-12-31"]
    assert _looks_like_prose("Acquisition We") is True
    assert _looks_like_prose("Purchase We") is True
    assert _looks_like_prose("AbbVie Inc") is False


def test_genuine_third_party_share_purchase_still_extracts():
    sentence = "On May 1, 2026, AbbVie Inc acquired 100% of the outstanding shares of Bright Labs Ltd. for $2 billion."
    events = _extract(sentence, "unrelated filer")
    assert len(events) == 1
    event = events[0]
    assert event.title == "AbbVie Inc 收购 100% Bright Labs Ltd"
    assert event.event_date == "2026-05-01"
    assert {x.role: x.name for x in event.entities} == {"acquirer": "AbbVie Inc", "target": "Bright Labs Ltd"}
