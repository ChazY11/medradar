"""Reader-facing relevance gate for intelligence events.

Generic health/business newswires publish non-device stories (pharma approvals, employee benefits,
cloud communications, foundation grants).  Event extraction may label them product_launch/licensing/
corporate_change, but that label is not evidence that the story belongs to MedRadar's medical-device
focus.  This module grades text/source without dropping cross-domain records: off-topic generic
newswire rows stay in the ledger and API, but readers should see them below core device/industry news.
"""
from __future__ import annotations

import re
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

#: These words can describe the subject of a device announcement, but in a summary they also
#: occur in ordinary business, specialty or physiology prose.  Production examples (2026-12-30):
#: a hospital revenue report mentioned an "orthopedic service line", a credentialing acquisition
#: mentioned "continuous monitoring", an anesthesia physicians' settlement matched "anesthes",
#: and a cycling/diabetes project mentioned "glucose".  For generic feeds they count in the
#: headline (which states the announcement), not when they occur only in the summary.
TITLE_ONLY_DEVICE_SIGNAL_TERMS = frozenset({
    "anesthes", "anaesthes", "glucose", "monitor", "orthopedic", "orthopaedic",
})

#: A privacy/security notice is not a product or partnership announcement, even when the
#: issuer's name contains a device word (e.g. an imaging-center data-privacy notice).
_ADMINISTRATIVE_NOTICE = re.compile(
    r"\bnotice of (?:a )?(?:(?:data|privacy|security)[ -]?){1,3}(?:event|incident|breach)\b",
    re.IGNORECASE,
)

#: A consumer fitness/strength-training wearable is not a medical device merely because the word
#: "wearable" also names patient devices. Measured production 2026-12-29 (PR Newswire Health):
#: Velocity AI was described as a "strength-training wearable" and "fitness tracker" for gym
#: coaching and classified core on the single signal "wearable". Only exclude when that is the
#: matched signal and explicit consumer-fitness context appears; a medical wearable with its own
#: clinical signal (monitor, sensor, defibrillator, rehabilitation, ...) stays core.
_CONSUMER_FITNESS_CONTEXT = re.compile(
    r"\b(?:fitness trackers?|strength[- ]training|gym(?: sessions?)?|workouts?)\b", re.IGNORECASE
)

#: Corporate IR feeds whose releases mix medical devices with unrelated businesses.  Measured in
#: production on 2026-12-30: ir_jnj had three automatic event-research tasks; two were oncology
#: drug approvals (TALVEY/DARZALEX) that received device dossiers with unrelated J&J device PMA/MDR
#: background.  The third, MONARCH urology, names a robotic/endoscopic platform and must pass.
#: Pure device feeds (ir_abbott/ir_boston*/ir_medtronic current records) stay on the curated path.
MIXED_FOCUS_SOURCES = ("ir_jnj",)

#: SEC EDGAR is curated for filings, but its acquisition extractor also emits historical
#: pharma/biotech deals. Measured on production 2026-12-30: J&J/Halda, Yellow Jersey,
#: Intra-Cellular, Ambrx and Proteologix were stored as device-research events even though
#: their own summaries explicitly describe clinical-stage biotech/bispecific-antibody assets;
#: the Ambrx dossier then attached unrelated J&J Surgical Vision PMAs and an Ethicon stapler
#: recall by parent name. Only explicit biopharma-only wording is rejected here. Device deals
#: (Medtronic/SPR Therapeutics, Shockwave, V-Wave) and sparse records (Firefly Bio) stay core,
#: and financial-note fragments remain a separate extraction defect rather than a topic guess.
SEC_EDGAR_SOURCE = "sec_edgar"
BIOPHARMA_ONLY_MARKERS = (
    "clinical-stage biotechnology",
    "biotechnology company",
    "biopharmaceutical company",
    "antibody drug conjugate",
    "bispecific antibody",
    "bispecific antibodies",
)
_MALFORMED_SEC_TARGET = re.compile(r"(?:收购|acquisition of|acquires?)\s+by the company\b")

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
    haystack = str(text or "").lower()
    for term in DEVICE_SIGNAL_TERMS:
        # Word-start boundary: prevents short signals such as "hip" matching "partnership" and
        # "ct" matching arbitrary substrings. Longer stems intentionally allow suffixes
        # (catheter -> catheters, anesthes -> anesthesia/anesthesiology).
        suffix = r"(?![a-z0-9])" if len(term) <= 4 else ""
        if re.search(r"(?<![a-z0-9])" + re.escape(term) + suffix, haystack):
            return term
    return ""


def contextual_device_signal(title: str, summary: str = "") -> str:
    """Device signal for an announcement: headline terms first, then summary-only strong terms.

    Ambiguous specialty/physiology words in ``TITLE_ONLY_DEVICE_SIGNAL_TERMS`` are evidence only
    in the headline.  Strong device nouns and phrases (catheter, 510(k), x-ray, ...) still count
    in the summary, so a terse headline with the device described in its first paragraph works.
    """
    headline = str(title or "").lower()
    for term in DEVICE_SIGNAL_TERMS:
        suffix = r"(?![a-z0-9])" if len(term) <= 4 else ""
        if re.search(r"(?<![a-z0-9])" + re.escape(term) + suffix, headline):
            return term
    body = str(summary or "").lower()
    for term in DEVICE_SIGNAL_TERMS:
        if term in TITLE_ONLY_DEVICE_SIGNAL_TERMS:
            continue
        suffix = r"(?![a-z0-9])" if len(term) <= 4 else ""
        if re.search(r"(?<![a-z0-9])" + re.escape(term) + suffix, body):
            return term
    return ""


def is_sec_edgar_acquisition(event: dict[str, Any]) -> bool:
    """SEC acquisitions are curated theses, with explicit biopharma-only exceptions below."""
    source = str(event.get("source_id") or event.get("source") or "").strip().lower()
    return source == SEC_EDGAR_SOURCE and str(event.get("event_type") or "").strip().lower() == "acquisition"


def classify_event(event: dict[str, Any]) -> dict[str, str]:
    """Return focus=core/off_topic and a short machine-readable reason.

    Generic newswires and mixed-topic corporate feeds need at least one device/technical signal in
    the headline or a non-ambiguous term in the summary; otherwise the item is off_topic and only
    lives in the secondary lane. Administrative privacy/security notices and consumer-fitness
    trackers whose only signal is "wearable" are also off_topic. Other
    curated sources (FDA/openFDA/MAUDE/CNINFO/MedTech Dive/MDO/health regulators and procurement)
    pass as core so a new or non-English source is not silently degraded by missing vocabulary.
    SEC acquisitions are the narrow exception: explicit biopharma-only descriptions or a malformed
    "by the Company" target are off_topic; device signals and sparse records stay core.
    """
    source = str(event.get("source_id") or event.get("source") or "")
    text = " ".join(str(event.get(key) or "") for key in ("title", "summary")).lower()
    if not requires_device_signal(source):
        if is_sec_edgar_acquisition(event):
            term = device_signal(text)
            if term:
                return {"focus": FOCUS_CORE, "reason": f"device_signal:{term}"}
            title = str(event.get("title") or "").lower()
            if _MALFORMED_SEC_TARGET.search(title):
                return {"focus": FOCUS_OFF_TOPIC, "reason": "malformed_sec_acquisition_target"}
            if any(marker in text for marker in BIOPHARMA_ONLY_MARKERS):
                return {"focus": FOCUS_OFF_TOPIC,
                        "reason": "sec_biopharma_only_acquisition_without_device_signal"}
        return {"focus": FOCUS_CORE, "reason": "curated_source"}
    title = str(event.get("title") or "")
    summary = str(event.get("summary") or "")
    if _ADMINISTRATIVE_NOTICE.search(title):
        return {"focus": FOCUS_OFF_TOPIC, "reason": "generic_newswire_administrative_notice"}
    term = contextual_device_signal(title, summary)
    if term:
        if term == "wearable" and _CONSUMER_FITNESS_CONTEXT.search(f"{title} {summary}"):
            return {"focus": FOCUS_OFF_TOPIC, "reason": "generic_newswire_consumer_fitness_wearable"}
        return {"focus": FOCUS_CORE, "reason": f"device_signal:{term}"}
    reason = ("mixed_focus_source_without_device_signal" if is_mixed_focus_source(source)
              else "generic_newswire_without_device_signal")
    return {"focus": FOCUS_OFF_TOPIC, "reason": reason}


def sort_rank(event: dict[str, Any]) -> int:
    """0 = core, 1 = off-topic (secondary lane)."""
    return 1 if classify_event(event)["focus"] == FOCUS_OFF_TOPIC else 0
