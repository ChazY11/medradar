"""RSS lead subjects stop before the headline action instead of becoming title fragments."""
from __future__ import annotations

import pytest

from medradar.intelligence.events.news_rss import _headline_subject, lead_events


@pytest.mark.parametrize(("title", "expected"), [
    ("Kelun-Biotech Announces NMPA Approval of Lunbotinib Fumarate Capsules", "Kelun-Biotech"),
    ("Apiject Announces FDA Approval Advancing its Plan for Blow-Fill-Seal", "Apiject"),
    ("Nona Biosciences Announces License Agreement with AstraZeneca", "Nona Biosciences"),
    ("Viatris Receives FDA Approval of KLADGLO", "Viatris"),
    ("Northeast Scientific Receives FDA 510(k) Clearance for Reprocessed Catheter", "Northeast Scientific"),
    ("Mabwell Receives NMPA Approval for Phase II Trial", "Mabwell"),
    ("Fortis Life Sciences Launches AbPico to Expand the Search for Binders", "Fortis Life Sciences"),
    ("Atlas Protocol Launches Clinician-Guided Platform", "Atlas Protocol"),
    ("Procare Solutions Launches AI Payments Agents", "Procare Solutions"),
    ("BRIJ Medical Announces Launch of BRIJ Ag", "BRIJ Medical"),
    ("Health Union Launches MATTER, a Behavioral Science Framework", "Health Union"),
    ("Transtek Launches TeleRPM Scale Gen 3", "Transtek"),
    ("Seoul Business Agency Launches Seoul Pavilion for CES 2027", "Seoul Business Agency"),
    ("WuXi Biologics Ireland Wins Partnership Alliance of the Year", "WuXi Biologics Ireland"),
    ("GIGAHEALTH LAUNCHES DATA-DRIVEN LONGEVITY PLATFORM", "GIGAHEALTH"),
    ("NCODA Launches NCODA Outreach, Inc.", "NCODA"),
    ("GRAIL Launches Underwritten Offering of Common Stock", "GRAIL"),
    ("Perspecta Launches Care Concierge", "Perspecta"),
    ("Lupeng Pharmaceutical Announces Publication of Rocbrutinib Review", "Lupeng Pharmaceutical"),
    ("Karmanos Partnership Offers Free Classes for Cancer Survivors", "Karmanos Partnership"),
    ("Organ Donor Justice: Ways & Means Report Alleges Corruption", "Organ Donor Justice"),
    ("Acme Corporation: Announces Next Phase of Its Programme", "Acme Corporation"),
])
def test_subject_is_name_prefix_not_action_phrase(title, expected):
    assert _headline_subject(title) == expected


@pytest.mark.parametrize("title", [
    "Powered by MRP Introduces DARWIN RFX for Skin Tightening",
    "Designed for Health Introduces a New Monitoring Platform",
    "Trusted with Care Launches a Connected Device",
])
def test_descriptive_opener_is_not_returned_as_a_truncated_subject(title):
    assert _headline_subject(title) == ""


def test_ampersand_is_part_of_company_name_and_launches_is_not():
    title = "Johnson & Johnson Launches MONARCH Platform for Urology"
    assert _headline_subject(title) == "Johnson & Johnson"
    event = lead_events([{
        "source_id": "news_prnews_health", "title": title,
        "link": "https://example.invalid/jj", "published": "2026-12-30T00:00:00+00:00", "summary": "",
    }])[0]
    assert event.entities[0].role == "subject"
    assert event.entities[0].name == "Johnson & Johnson"
    assert event.entities[0].raw == "Johnson & Johnson"
    assert event.confidence == 0.30


def test_non_matching_title_keeps_placeholder_instead_of_fabricating_a_subject():
    event = lead_events([{
        "source_id": "news_prnews_health", "title": "510(k) clearance for new monitoring platform",
        "link": "https://example.invalid/clearance", "published": "2026-12-30T00:00:00+00:00", "summary": "",
    }])[0]
    assert event.entities[0].name == "（标题未给出主体）"
    assert event.entities[0].raw == ""


@pytest.mark.parametrize(("title", "expected"), [
    ("Innogen's Efsubaglutide Alfa Once-Every-Two-Weeks Dosing Regimen Approved in China", "Innogen"),
    ("ADC Therapeutics' Licensing Partner, Tanabe Pharma, Receives Acceptance", "ADC Therapeutics"),
    ("Johnson & Johnson’s MONARCH Platform Launches in the United States", "Johnson & Johnson"),
    ("Johnson & Johnson's MONARCH Platform Launches in the United States", "Johnson & Johnson"),
    ("O'Reilly Medical Announces a New Monitoring Platform", "O'Reilly Medical"),
])
def test_possessive_tokens_are_cleaned_without_breaking_internal_apostrophes(title, expected):
    assert _headline_subject(title) == expected


def test_curly_possessive_in_lead_event_keeps_full_company_subject():
    event = lead_events([{
        "source_id": "news_prnews_health",
        "title": "Johnson & Johnson’s MONARCH Platform Launches for Urology",
        "link": "https://example.invalid/jj-curly", "published": "2026-12-30T00:00:00+00:00", "summary": "",
    }])[0]
    assert event.entities[0].role == "subject"
    assert event.entities[0].name == "Johnson & Johnson"
    assert event.confidence == 0.30


@pytest.mark.parametrize(("title", "expected"), [
    # Registered/trademark glyphs are typography, not a word boundary.
    ("CatsOnly™ Builds on Strong Launch Year With Denver Growth", "CatsOnly"),
    ("New England Biolabs® launches Monarch dsRNA Removal Kit", "New England Biolabs"),
    ("Narrative Performance Lab™ Launches Cost of Care Labs", "Narrative Performance Lab"),
    ("Subcutaneous Leqembi® launched in China for initiation treatment", "Subcutaneous Leqembi"),
    # "Partners" belongs to the company name when the next token is the verb.
    ("Advanced MedAesthetic Partners Signs Ignite Partnership with Heyday", "Advanced MedAesthetic Partners"),
    ("Provident Healthcare Partners Advises Solomon Family Dentistry", "Provident Healthcare Partners"),
    # Control: here "Partners" is the verb and "with" is not a following headline predicate.
    ("Acme Partners with Beta on a Connected Device", "Acme"),
    # A short intervening adverb is not part of the company name.
    ("Asymchem Successfully Completes Its First EMA-Coordinated Inspection", "Asymchem"),
    ("Acme Builds a Next-Generation Monitoring Platform", "Acme"),
])
def test_trademark_glyphs_adverbs_and_partners_boundary_do_not_leak_into_subject(title, expected):
    assert _headline_subject(title) == expected


def test_trademark_in_lead_event_is_cleaned_without_truncating_the_company():
    event = lead_events([{
        "source_id": "news_prnews_health",
        "title": "New England Biolabs® launches Monarch® dsRNA Removal Kit",
        "link": "https://example.invalid/neb", "published": "2026-12-30T00:00:00+00:00", "summary": "",
    }])[0]
    assert event.entities[0].role == "subject"
    assert event.entities[0].name == "New England Biolabs"
    assert event.entities[0].raw == "New England Biolabs"


@pytest.mark.parametrize(("title", "expected"), [
    ("This Fall, Summit Care Management Celebrates Their Partnership with The Tampa Bay Buccaneers", "Summit Care Management"),
    ("This Spring, Vertex Medical Announces a Connected Monitoring Platform", "Vertex Medical"),
    ("Earlier this year, Acme Robotics Launched a Surgical Navigation System", "Acme Robotics"),
    # Controls: no comma-terminated calendar introduction; these are name prefixes.
    ("Next Winter Labs Launches a New Catheter Platform", "Next Winter Labs"),
    ("This Moment Health Introduces a Remote Monitoring Kit", "This Moment Health"),
])
def test_comma_terminated_temporal_intro_is_skipped_before_subject_extraction(title, expected):
    assert _headline_subject(title) == expected


def test_temporal_intro_with_celebrates_does_not_leak_into_lead_event_subject():
    event = lead_events([{
        "source_id": "news_prnews_health",
        "title": "This Fall, Summit Care Management Celebrates Their Partnership with The Tampa Bay Buccaneers",
        "link": "https://example.invalid/summit", "published": "2026-12-30T00:00:00+00:00", "summary": "",
    }])[0]
    assert event.entities[0].role == "subject"
    assert event.entities[0].name == "Summit Care Management"
    assert event.entities[0].raw == "Summit Care Management"
