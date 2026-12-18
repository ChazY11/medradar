"""Reader-facing relevance gate for intelligence events.

Generic health/business newswires publish non-device stories (pharma approvals, employee benefits,
cloud communications, foundation grants).  Event extraction may label them product_launch/licensing/
corporate_change, but that label is not evidence that the story belongs to MedRadar's medical-device
focus.  This module grades text/source without dropping cross-domain records: off-topic generic
newswire rows stay in the ledger and API, but readers should see them below core device/industry news.
"""
from __future__ import annotations

from typing import Any

#: Ten focus areas: patient monitoring; respiratory/anaesthesia; imaging/ultrasound; cardiovascular
#: intervention; EP/ablation; surgical energy; staplers/MIS; medical sensors; materials/manufacturing;
#: strategy/M&A.  Terms are deliberately device/technical signals, not generic "health"/"medical" words.
DEVICE_SIGNAL_TERMS = (
    "medical device", "medtech", "med-tech", "510(k)", "ce mark", "fda clearance", "fda cleared",
    "pma approval", "catheter", "stent", "implant", "embolic", "atherectomy",
    "robotic", "endoscop", "imaging", "ultrasound", "monitor", "ventilator", "anaesthes", "anesthes",
    "respirat", "dialysis", "infusion", "pacemaker", "defibrillator", "electrophysiolog", "ablation",
    "orthopedic", "orthopaedic", "prosthes", "biopsy", "glucose", "coagulation", "diagnostic test",
    "diagnostics", "point-of-care", "pcr", "cancer detection", "screening test", "incision",
    "wound care", "fracture fixation", "nail system", "breast pump", "rehabilitation",
    "therapy system", "medical system", "device", "sensor", "wearable", "oximet",
    "blood pressure", "stethoscope", "mri", "ct scanner", "x-ray", "fluoroscop", "mammograph",
    "stapler", "anastom", "laparoscop", "insufflat", "electrosurg", "energy device",
    "cryoablat", "pulsed field", "ivus", "oct imaging", "guidewire", "delivery system",
    "hip", "knee", "spine", "dental implant", "hearing aid", "insulin pump", "specimen",
    "assay", "sequencer", "endoscope", "external defibrillator", "patient monitor",
)

#: Sources that mix healthcare/business press releases with device news.
GENERIC_NEWSWIRE_SOURCES = (
    "news_prnews_health", "news_prnews_business", "news_businesswire", "news_globenewswire",
)

FOCUS_CORE = "core"
FOCUS_OFF_TOPIC = "off_topic"


def device_signal_text() -> str:
    return " | ".join(DEVICE_SIGNAL_TERMS)


def is_generic_newswire(source_id: str) -> bool:
    source = str(source_id or "").strip().lower()
    return source in GENERIC_NEWSWIRE_SOURCES or source.startswith("news_prnews")


def classify_event(event: dict[str, Any]) -> dict[str, str]:
    """Return focus=core/off_topic and a short machine-readable reason.

    Only generic newswires are gated.  Curated sources (FDA/openFDA/MAUDE/SEC/CNINFO/MedTech Dive/
MDO/health regulators and procurement) pass as core so a new or non-English source is not silently
degraded by missing vocabulary.  A generic newswire item needs at least one device/technical signal
in title+summary; otherwise it is off_topic and only lives in the secondary lane.
    """
    source = str(event.get("source_id") or event.get("source") or "")
    text = " ".join(str(event.get(key) or "") for key in ("title", "summary")).lower()
    if not is_generic_newswire(source):
        return {"focus": FOCUS_CORE, "reason": "curated_source"}
    import re as _re
    for term in DEVICE_SIGNAL_TERMS:
        # Word-start boundary: prevents short signals such as "hip" matching "partnership" and
        # "ct" matching arbitrary substrings. Longer stems intentionally allow suffixes
        # (catheter -> catheters, anesthes -> anesthesia/anesthesiology).
        suffix = r"(?![a-z0-9])" if len(term) <= 4 else ""
        if _re.search(r"(?<![a-z0-9])" + _re.escape(term) + suffix, text):
            return {"focus": FOCUS_CORE, "reason": f"device_signal:{term}"}
    return {"focus": FOCUS_OFF_TOPIC, "reason": "generic_newswire_without_device_signal"}


def sort_rank(event: dict[str, Any]) -> int:
    """0 = core, 1 = off-topic (secondary lane)."""
    return 1 if classify_event(event)["focus"] == FOCUS_OFF_TOPIC else 0
