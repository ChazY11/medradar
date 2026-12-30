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
])
def test_subject_is_name_prefix_not_action_phrase(title, expected):
    assert _headline_subject(title) == expected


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
