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
    "pma approval", "catheter", "stent", "implant", "embolic", "atherectomy", "carotid",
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

#: Corporate IR feeds whose releases mix medical devices with unrelated businesses.  Measured in
#: production on 2026-12-30: ir_jnj had three automatic event-research tasks; two were oncology
#: drug approvals (TALVEY/DARZALEX) that received device dossiers with unrelated J&J device PMA/MDR
#: background.  The third, MONARCH urology, names a robotic/endoscopic platform and must pass.
#: Pure device feeds (ir_abbott/ir_boston*/ir_medtronic current records) stay on the curated path.
MIXED_FOCUS_SOURCES = ("ir_jnj",)

FOCUS_CORE = "core"
FOCUS_OFF_TOPIC = "off_topic"


def device_signal_text() -> str:
    return " | ".join(DEVICE_SIGNAL_TERMS)


def is_generic_newswire(source_id: str) -> bool:
    source = str(source_id or "").strip().lower()
    return source in GENERIC_NEWSWIRE_SOURCES or source.startswith("news_prnews")


def is_mixed_focus_source(source_id: str) -> bool:
    """A corporate feed that publishes both device news and unrelated healthcare/business news."""
    return str(source_id or "").strip().lower() in MIXED_FOCUS_SOURCES


def requires_device_signal(source_id: str) -> bool:
    """Whether title+summary must carry a device signal before this source counts as core."""
    return is_generic_newswire(source_id) or is_mixed_focus_source(source_id)


def device_signal(text: str) -> str:
    """Return the device/technical term found in text, or an empty string."""
    import re as _re

    haystack = str(text or "").lower()
    for term in DEVICE_SIGNAL_TERMS:
        # Word-start boundary: prevents short signals such as "hip" matching "partnership" and
        # "ct" matching arbitrary substrings. Longer stems intentionally allow suffixes
        # (catheter -> catheters, anesthes -> anesthesia/anesthesiology).
        suffix = r"(?![a-z0-9])" if len(term) <= 4 else ""
        if _re.search(r"(?<![a-z0-9])" + _re.escape(term) + suffix, haystack):
            return term
    return ""


def classify_event(event: dict[str, Any]) -> dict[str, str]:
    """Return focus=core/off_topic and a short machine-readable reason.

    Generic newswires and mixed-topic corporate feeds need at least one device/technical signal in
    title+summary; otherwise the item is off_topic and only lives in the secondary lane.  Curated
    sources (FDA/openFDA/MAUDE/SEC/CNINFO/MedTech Dive/MDO/health regulators and procurement) pass
    as core so a new or non-English source is not silently degraded by missing vocabulary.
    """
    source = str(event.get("source_id") or event.get("source") or "")
    text = " ".join(str(event.get(key) or "") for key in ("title", "summary")).lower()
    if not requires_device_signal(source):
        return {"focus": FOCUS_CORE, "reason": "curated_source"}
    term = device_signal(text)
    if term:
        return {"focus": FOCUS_CORE, "reason": f"device_signal:{term}"}
    reason = ("mixed_focus_source_without_device_signal" if is_mixed_focus_source(source)
              else "generic_newswire_without_device_signal")
    return {"focus": FOCUS_OFF_TOPIC, "reason": reason}


def sort_rank(event: dict[str, Any]) -> int:
    """0 = core, 1 = off-topic (secondary lane)."""
    return 1 if classify_event(event)["focus"] == FOCUS_OFF_TOPIC else 0
