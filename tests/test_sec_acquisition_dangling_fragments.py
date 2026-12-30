"""R193 production replay of SEC acquisition extraction: stop malformed party fragments.

Three grammar defects remained in the deployed extractor on 2026-12-30:

* GE HealthCare's Intelerad deal title swallowed "for approximately $ 2" because the
  stock-ownership cleaner only cut "for $..." and not an adverb between them.
* Lantheus' acquired-from sentences named the seller in a leading "from ..." phrase;
  that phrase is not the asset or company acquired.
* A GKE paragraph captured the section heading + pronoun as an acquirer
  ("Acquisition We") and the fiscal period-end as the deal date. No event is better
  than publishing that malformed event; genuine third-party deals must still extract.

Measured production summaries are kept verbatim below. These are precision guards only;
the raw evidence/quote is retained and no historical rows are mutated by extraction.
"""
from medradar.intelligence.events.extract import (
    _clean_target,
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


def test_ownership_target_with_intermediate_consideration_word_keeps_only_company():
    sentence = (
        "Intelerad On March 18, 2026, the Company acquired 100 % of the stock of Intelerad "
        "for approximately $ 2,293 million in cash, net of cash acquired."
    )
    events = _extract(sentence, "GE HealthCare")
    assert len(events) == 1
    event = events[0]
    assert event.title == "GE HealthCare 收购 100% Intelerad"
    assert event.event_date == "2026-03-18"
    names = {entity.role: entity.name for entity in event.entities}
    assert names == {"acquirer": "GE HealthCare", "target": "Intelerad"}
    assert "approximately" not in event.title and "$" not in event.title
    # The raw capture keeps what the regex saw; the evidence remains auditable.
    assert {entity.role: entity.raw for entity in event.entities}["target"] == "the stock of Intelerad for approximately $ 2"


def test_consideration_tail_does_not_trim_ordinary_for_inside_a_company_name():
    assert _clean_target("the stock of Institute for Medical Research") == "Institute for Medical Research"
    assert _clean_target("the stock of Intelerad for approximately $ 2") == "Intelerad"
    assert _clean_target("the issued share capital of LEX Diagnostics Limited for cash consideration of $100") == "LEX Diagnostics Limited"


def test_prepositional_seller_phrase_is_not_an_acquisition_target():
    first = (
        "RM2 Asset Purchase On July 3, 2024, the Company acquired from Life Molecular Imaging "
        "(now known as Lantheus Biosciences) th e global rights to RM2, a gastrin-releasing "
        "peptide receptor-targeting agent."
    )
    second = (
        "RM2 Asset Purchase On July 3, 2024, the Company acquired from Lantheus Biosciences "
        "th e global rights to RM2, a gastrin-releasing peptide receptor-targeting agent."
    )
    assert _extract(first, "Lantheus") == []
    assert _extract(second, "Lantheus") == []
    assert _is_non_entity_target("from Life Molecular Imaging") is True
    assert _is_non_entity_target("by the Company") is True
    assert _is_non_entity_target("Fromage Medical Ltd") is False


def test_narrative_heading_and_pronoun_do_not_become_an_acquirer_or_invented_deal_date():
    summary = (
        "We generate Calibration Solutions sales through our direct sales personnel and through independent distributors. "
        "Corporate and Other Corporate and other consists of unallocated corporate expenses and other business activities. "
        "Other Matters Relating to Our Business as a Whole Acquisitions Year ended March 31, 2024 Acquisition We acquired "
        "100% of the outstanding shares of GKE GmbH and SAL GmbH on October 16, 2023, and effective December 31, 2023, "
        "we acquired 100% of the outstanding shares of Beijing GKE Science & Technology Co."
    )
    assert _extract(summary, "GKE") == []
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
