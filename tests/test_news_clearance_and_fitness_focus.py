"""Consumer fitness trackers are secondary; product clearance outranks incidental venture wording."""
from __future__ import annotations

from medradar.intelligence.events.news_rss import lead_events
from medradar.radar.event_focus import classify_event


VELOCITY_TITLE = (
    "Navy SEAL Veteran Launches Velocity AI at CES, The First Dedicated Strength-Training "
    "Wearable and AI Coaching Platform"
)
VELOCITY_SUMMARY = (
    "More Than A Fitness Tracker, Velocity AI Measures What Matters In Strength Training With "
    "Real-Time Coaching and Feedback Before, During, and After A Gym Session"
)


def test_strength_training_fitness_tracker_is_not_core_when_wearable_is_the_only_signal():
    event = {"source_id": "news_prnews_health", "event_type": "product_launch",
             "title": VELOCITY_TITLE, "summary": VELOCITY_SUMMARY}
    assert classify_event(event) == {
        "focus": "off_topic", "reason": "generic_newswire_consumer_fitness_wearable",
    }


def test_medical_wearables_and_explicit_device_signals_are_not_caught_by_the_fitness_exclusion():
    clinical = classify_event({
        "source_id": "news_prnews_health", "title": "Neuromod launches a wearable for patients with tremor",
        "summary": "A clinician-configurable wrist wearable for symptom tracking.",
    })
    assert clinical == {"focus": "core", "reason": "device_signal:wearable"}
    # Stronger clinical signal wins even if a marketing summary mentions fitness.
    mixed = classify_event({
        "source_id": "news_prnews_health",
        "title": "Acme launches wearable cardiac monitor for arrhythmia detection",
        "summary": "The medical monitor also supports wellness and fitness tracking in daily life.",
    })
    assert mixed["focus"] == "core" and mixed["reason"] in {
        "device_signal:monitor", "device_signal:wearable",
    }
    # Curated sources do not go through the generic-newswire lexical gate.
    curated = classify_event({"source_id": "news_medtechdive", "title": VELOCITY_TITLE,
                              "summary": VELOCITY_SUMMARY})
    assert curated == {"focus": "core", "reason": "curated_source"}


def _item(title: str, summary: str = "") -> dict:
    return {
        "source_id": "news_prnews_health", "title": title, "link": "https://example.invalid/item",
        "published": "2026-12-31T00:00:00+00:00", "summary": summary,
    }


def test_clearance_and_launch_milestone_outrank_incidental_joint_venture_or_partnership():
    title = (
        "Co-Diagnostics' Joint Venture CoSara Diagnostics Receives CDSCO Clearance in India for "
        "Point-of-Care PCR Tuberculosis Test, Launching a New Chapter in Global Molecular Diagnostics"
    )
    event = lead_events([_item(title)])[0]
    assert event.event_type == "product_launch"
    assert event.entities[0].name == "Co-Diagnostics"
    assert event.evidence[0].quote == title[:300]
    partnership = lead_events([_item(
        "Acme Medical announces strategic partnership and receives FDA 510(k) clearance for catheter"
    )])[0]
    assert partnership.event_type == "product_launch"


def test_transaction_story_without_product_milestone_stays_licensing():
    event = lead_events([_item(
        "Nona Biosciences Announces License Agreement with AstraZeneca to Advance Next-Generation T-Cell Engagers"
    )])[0]
    assert event.event_type == "licensing"
    # Generic "launch a partnership" is not a product milestone merely because launch appears.
    launch_partnership = lead_events([_item(
        "XtalPi and JW Holdings Launch Exclusive Commercial Partnership to Roll Out Physical AI Laboratories"
    )])[0]
    assert launch_partnership.event_type == "licensing"


def test_editorial_about_already_cleared_devices_is_not_a_new_approval_lead():
    # Natural news_mdo row inserted on 2026-12-31 02:50 CST. "cleared device" is an adjective in
    # an adoption analysis, not a company receiving a new clearance. It must not mint an event.
    assert lead_events([_item(
        "The three tests that decide whether a cleared device gets used",
        "While every medical device company celebrates clearances, some cleared devices never get used.",
    )]) == []


def test_explicit_regulator_or_passive_clearance_still_labels_a_product_milestone():
    for title in (
        "Acme Medical wins FDA approval for its next-generation catheter",
        "Acme Medical announces its device cleared by the FDA for intracranial use",
        "Health Canada clears Acme Medical's portable monitor",
    ):
        event = lead_events([_item(title)])[0]
        assert event.event_type == "product_launch"
