"""Structured parameters out of 510(k) device descriptions.

What this is and what it is not
-------------------------------
A 510(k) Summary states what the manufacturer says the device is and how it works. When a summary
says "0.014 inch guidewire" or "120 mmHg", that is a **claim made in that document**, not a
verified engineering specification. Every parameter this module produces therefore carries:

* ``document`` - the K number it came from,
* ``sentence`` - the clause it was read out of, because a bare number is not a specification,
* ``assertion`` - literally ``"manufacturer_statement_in_510k_summary"``.

A reader must be able to see that provenance without asking. Summing these into a "spec sheet"
would be inventing a document the manufacturer never wrote.

Why the context is kept
-----------------------
Measured on the corpus: the same digits appear as a length, a diameter and a catalogue number in
adjacent sentences. "0.014" is a wire diameter in one clause and part of a list number in the next,
so a parameter without its sentence cannot be checked by anyone.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from .pdf_shift import _shift_chars

#: Unit -> (canonical unit, quantity). Only units that appear in device summaries are listed;
#: anything else is deliberately dropped rather than guessed at.
UNITS: dict[str, tuple[str, str]] = {
    # length
    "mm": ("mm", "length"), "millimeter": ("mm", "length"), "millimeters": ("mm", "length"),
    "cm": ("cm", "length"), "centimeter": ("cm", "length"), "centimeters": ("cm", "length"),
    "m": ("m", "length"), "inch": ("in", "length"), "inches": ("in", "length"),
    "in": ("in", "length"), "ft": ("ft", "length"), "feet": ("ft", "length"),
    "µm": ("µm", "length"), "μm": ("µm", "length"), "um": ("µm", "length"),
    "micron": ("µm", "length"), "microns": ("µm", "length"), "nm": ("nm", "length"),
    # rotational speed: centrifuges, surgical motors, drill consoles
    "rpm": ("rpm", "speed"), "rpm.": ("rpm", "speed"),
    # catheter and needle gauges
    "fr": ("Fr", "gauge"), "french": ("Fr", "gauge"),
    # Uppercase ``G`` (needle gauge, e.g. 21G) is handled before lowercasing in normalise_unit();
    # the lowercase key below is the SI mass unit gram. Keeping an earlier lowercase "g" here
    # was dead because the mass entry overwrote it.
    "ga": ("ga", "gauge"), "gauge": ("ga", "gauge"),
    # volume and flow
    "ml": ("mL", "volume"), "mℓ": ("mL", "volume"), "μl": ("µL", "volume"),
    "ul": ("µL", "volume"), "l": ("L", "volume"),
    "ml/min": ("mL/min", "flow"), "l/min": ("L/min", "flow"), "ml/h": ("mL/h", "flow"),
    "ml/hr": ("mL/h", "flow"), "lpm": ("L/min", "flow"),
    # pressure
    "mmhg": ("mmHg", "pressure"), "kpa": ("kPa", "pressure"), "pa": ("Pa", "pressure"),
    "psi": ("psi", "pressure"), "bar": ("bar", "pressure"),
    "cmh2o": ("cmH2O", "pressure"),
    # electrical
    "v": ("V", "voltage"), "mv": ("mV", "voltage"), "kv": ("kV", "voltage"),
    "ma": ("mA", "current"), "µa": ("µA", "current"), "ua": ("µA", "current"),
    "w": ("W", "power"), "mw": ("mW", "power"), "kw": ("kW", "power"),
    # Round 648: 220 Watts was invisible because only the symbol was listed. Manufacturers write the
    # word out as often as the symbol, and K250657 states its maximum output that way.
    "watt": ("W", "power"), "watts": ("W", "power"),
    "kilowatt": ("kW", "power"), "kilowatts": ("kW", "power"),
    "hz": ("Hz", "frequency"), "khz": ("kHz", "frequency"), "mhz": ("MHz", "frequency"),
    "ghz": ("GHz", "frequency"), "bps": ("bps", "rate"),
    # temperature
    "°c": ("°C", "temperature"), "ºc": ("°C", "temperature"), "degc": ("°C", "temperature"),
    "°f": ("°F", "temperature"), "ºf": ("°F", "temperature"),
    # mass and concentration
    "mg": ("mg", "mass"), "g": ("g", "mass"), "kg": ("kg", "mass"), "µg": ("µg", "mass"),
    "ug": ("µg", "mass"),
    "mg/ml": ("mg/mL", "concentration"), "mg/l": ("mg/L", "concentration"),
    "mmol/l": ("mmol/L", "concentration"), "meq/l": ("mEq/L", "concentration"),
    "%": ("%", "percentage"), "ppm": ("ppm", "concentration"),
    # time
    "ms": ("ms", "time"), "µs": ("µs", "time"), "us": ("µs", "time"),
    "s": ("s", "time"), "sec": ("s", "time"), "seconds": ("s", "time"),
    "min": ("min", "time"), "minutes": ("min", "time"),
    "h": ("h", "time"), "hr": ("h", "time"), "hours": ("h", "time"),
    # radiation and imaging
    "mgy": ("mGy", "dose"), "gy": ("Gy", "dose"), "kvp": ("kVp", "dose"),
    "mas": ("mAs", "dose"), "ct": ("ct", "other"),
}

#: Compound units whose denominator changes the meaning of the numerator.  The base pattern first
#: sees ``mg`` in ``mg/dL``, ``g`` in ``g/L``, ``µg`` in ``µg/mL``, ``m`` in ``m/z``, ``mW`` in
#: ``mW/cm 2`` and ``µg`` in ``µg/cm²``; publishing those as mass/length/power silently discards the
#: denominator.  Keys are the raw numerator+denominator spelling, lowercased with whitespace removed
#: and Greek mu folded to the micro sign.  Values use the same (canonical unit, quantity) shape as
#: ``UNITS``.  ``extract_parameters`` joins the matched base unit with the immediately following
#: slash-denominator before calling :func:`normalise_unit`.
COMPOUND_UNITS: dict[str, tuple[str, str]] = {
    "mg/dl": ("mg/dL", "concentration"),
    "g/l": ("g/L", "concentration"),
    "µg/ml": ("µg/mL", "concentration"),
    "ug/ml": ("µg/mL", "concentration"),
    "mg/glove": ("mg/glove", "mass_per_glove"),
    "ml/h/site": ("mL/h/site", "flow_per_site"),
    "µg/cm²": ("µg/cm²", "areal_density"),
    "ug/cm²": ("µg/cm²", "areal_density"),
    "µg/cm2": ("µg/cm²", "areal_density"),
    "ug/cm2": ("µg/cm²", "areal_density"),
    "m/z": ("m/z", "mass_to_charge"),
    "mw/cm²": ("mW/cm²", "power_density"),
    "mw/cm2": ("mW/cm²", "power_density"),
}

#: Length units raised to a separated ASCII exponent by pdftotext.  ``19 cm 2 (500 mg)`` in
#: K260058 is 19 cm² of dressing, not a 19 cm length; ``0.78 ft 3 (22 liters)`` in K260354 is a
#: chamber volume, not a diameter in feet.  Only explicit caret powers or a standalone 2/3 at a
#: punctuation boundary qualify — a range tail such as ``10 mm 3.5`` or ``2-10mm`` is not a power.
_POWERED_UNITS: dict[tuple[str, str], tuple[str, str]] = {
    ("mm", "2"): ("mm²", "area"), ("cm", "2"): ("cm²", "area"), ("m", "2"): ("m²", "area"),
    ("in", "2"): ("in²", "area"), ("ft", "2"): ("ft²", "area"), ("µm", "2"): ("µm²", "area"),
    ("nm", "2"): ("nm²", "area"),
    ("mm", "3"): ("mm³", "volume"), ("cm", "3"): ("cm³", "volume"), ("m", "3"): ("m³", "volume"),
    ("in", "3"): ("in³", "volume"), ("ft", "3"): ("ft³", "volume"), ("µm", "3"): ("µm³", "volume"),
    ("nm", "3"): ("nm³", "volume"),
}
#: ``cm^2`` is unambiguous; a plain separated digit must not be the start of another number
#: (``3.5``, ``2,560``, a range ``2-10``) or of the next measurement (``2 years``).
_TRAILING_POWER = re.compile(
    r"(?:\s*\^\s*(?P<caret>[23])(?![\w,\-/])(?!\.\d)"
    r"|\s+(?P<plain>[23])(?![\w,\-/])(?!\.\d)(?=\s*(?:[()\[\];:/.]|\r?\n|$)))"
)
#: pdftotext can leave a space or line break inside the millimetre symbol (``20m m``, ``3m m``).
_SPLIT_MILLIMETRE = re.compile(r"\s*m(?![\w])")

#: Case-sensitive molar concentration units. The general table is matched with re.IGNORECASE for
#: ordinary spelling variants (MMHG, ml, KG, ...), but that made ``mM`` (millimolar) look like ``mm``
#: (millimetre), with analogous collisions for micro/nanomolar against micro/nanometre. K261143's
#: formulation buffer says ``1 mM EDTA`` and was published as ``1 mm`` length. Preserve the exact
#: symbols before lowercasing; both micro-sign and Greek-mu spellings are included.
_CASE_SENSITIVE_UNITS: dict[str, tuple[str, str]] = {
    "mM": ("mM", "concentration"),
    "uM": ("µM", "concentration"),
    "µM": ("µM", "concentration"),
    "μM": ("µM", "concentration"),
    "nM": ("nM", "concentration"),
}

#: Units whose names collide with ordinary English words are only accepted when a digit directly
#: precedes them, which the pattern already requires. ``g``, ``m``, ``l``, ``s``, ``in`` and ``ct``
#: are the ambiguous ones and are listed here so a change to the pattern cannot silently loosen them.
AMBIGUOUS = ("g", "m", "l", "s", "in", "ct", "v", "w", "h", "min")

#: Six integer digits: "10000 mL/min" and "12000 rpm" are real specifications, and the four-digit
#: ceiling that used to live here silently dropped every five-digit value - a recall hole that read
#: as high precision. The plausibility range below is what now keeps the impossible ones out, so the
#: pattern may be generous.
NUMBER = r"\d{1,6}(?:[.,]\d{1,4})?"
_UNIT_ALTERNATION = "|".join(
    sorted((re.escape(unit) for unit in UNITS), key=len, reverse=True))
PATTERN = re.compile(
    rf"(?<![\w.])(?P<value>{NUMBER})\s*(?P<unit>{_UNIT_ALTERNATION})(?![\w])",
    re.IGNORECASE)

SENTENCE_SPLIT = re.compile(r"(?<=[.;:])\s+")
MAX_PARAMETERS = 400

ASSERTION = "manufacturer_statement_in_510k_summary"

#: What a number in each unit can physically be on a medical device.
#:
#: Measured on the harvested corpus: a raw number-with-unit scan keeps about 40% of what it finds
#: after page furniture is removed, and a further share is arithmetically impossible - a steam
#: steriliser "250 °F" is a real specification, "12500 °F" is an OCR artefact or a model number
#: that happened to sit next to a degree sign. Ranges are deliberately generous at both ends: the
#: job is to drop the impossible, not to second-guess a manufacturer.
PLAUSIBLE: dict[str, tuple[float, float]] = {
    # length
    "mm": (0.001, 5000.0), "cm": (0.001, 500.0), "m": (0.0001, 50.0),
    "in": (0.0001, 500.0), "ft": (0.001, 100.0),
    "µm": (0.0001, 5000.0), "nm": (0.0001, 100000.0),
    # two- and three-dimensional length units separated by pdftotext (generous physical bounds)
    "mm²": (1e-6, 1e8), "cm²": (1e-8, 1e6), "m²": (1e-10, 1e5),
    "in²": (1e-8, 1e6), "ft²": (1e-8, 1e5), "µm²": (1e-10, 1e10), "nm²": (1e-12, 1e12),
    "mm³": (1e-9, 1e12), "cm³": (1e-12, 1e8), "m³": (1e-15, 1e4),
    "in³": (1e-12, 1e8), "ft³": (1e-12, 1e6), "µm³": (1e-15, 1e12), "nm³": (1e-18, 1e15),
    # rotational speed
    "rpm": (0.1, 200000.0),
    # gauges: French and Birmingham wire gauge both live in the low tens
    "Fr": (0.5, 40.0), "ga": (0.5, 40.0),
    # volume and flow
    "mL": (0.0001, 20000.0), "L": (0.00001, 500.0), "µL": (0.0001, 100000.0),
    "mL/min": (0.0001, 20000.0), "L/min": (0.00001, 500.0), "mL/h": (0.0001, 20000.0),
    # pressure
    "mmHg": (0.01, 2000.0), "kPa": (0.001, 300.0), "Pa": (0.01, 300000.0),
    "psi": (0.01, 2000.0), "bar": (0.0001, 200.0), "cmH2O": (0.01, 1000.0),
    # electrical
    "V": (0.001, 100000.0), "mV": (0.0001, 100000.0), "kV": (0.001, 500.0),
    "mA": (0.0001, 20000.0), "µA": (0.0001, 1000000.0),
    "W": (0.0001, 20000.0), "mW": (0.0001, 100000.0), "kW": (0.0001, 200.0),
    "Hz": (0.01, 1000000.0), "kHz": (0.001, 1000.0), "MHz": (0.0001, 200.0),
    "GHz": (0.00001, 20.0), "bps": (1.0, 1000000000.0),
    # temperature, negative allowed
    "°C": (-100.0, 2000.0), "°F": (-148.0, 3600.0),
    # mass and concentration
    "mg": (0.0001, 100000.0), "g": (0.0001, 10000.0), "kg": (0.0001, 1000.0),
    "µg": (0.0001, 10000000.0),
    "mg/mL": (0.00001, 2000.0), "mg/L": (0.00001, 100000.0),
    "mg/dL": (0.00001, 100000.0), "g/L": (0.00001, 5000.0),
    "µg/mL": (0.000001, 1000000.0), "mg/glove": (0.000001, 100000.0),
    "mL/h/site": (0.0001, 20000.0), "µg/cm²": (0.0000001, 1000000.0),
    "m/z": (0.000001, 1000000000.0), "mW/cm²": (0.0000001, 1000000.0),
    "mM": (0.000000001, 1000000000.0), "µM": (0.000000001, 1000000000.0),
    "nM": (0.000000001, 1000000000.0),
    "mmol/L": (0.00001, 5000.0), "mEq/L": (0.00001, 1000.0),
    "%": (0.0, 100.0), "ppm": (0.0, 1000000.0),
    # time
    "ms": (0.0001, 10000000.0), "µs": (0.0001, 1000000000.0),
    "s": (0.00001, 1000000.0), "min": (0.00001, 100000.0), "h": (0.00001, 10000.0),
    # radiation and imaging
    "mGy": (0.00001, 500.0), "Gy": (0.000001, 100.0),
    "kVp": (10.0, 300.0), "mAs": (0.01, 5000.0),
}

#: Units that carry no numeric magnitude, so no range can be checked.
NON_NUMERIC_UNITS = frozenset({"ct"})

_THOUSANDS = re.compile(r"^\d{1,3}(?:,\d{3})+(?:\.\d+)?$")
_DECIMAL_COMMA = re.compile(r"^\d+,\d+$")


def parse_number(raw: str) -> float | None:
    """Read a printed number without guessing its locale wrongly.

    ``1,000`` in an English 510(k) summary is one thousand; ``1,5`` in a translated one is one and
    a half. A blanket ``replace(",", ".")`` turns the first into 1.0 and silently understates a
    specification by three orders of magnitude, which is worse than dropping it.
    """
    text = str(raw or "").strip().replace(" ", "")
    if not text:
        return None
    if _THOUSANDS.match(text):
        text = text.replace(",", "")
    elif _DECIMAL_COMMA.match(text):
        text = text.replace(",", ".")
    else:
        text = text.replace(",", "")
    try:
        return float(text)
    except ValueError:
        return None


def implausibility(value: str, unit: str) -> str | None:
    """Why a value cannot be a specification in this unit, or ``None`` if it can."""
    if unit in NON_NUMERIC_UNITS:
        return None
    bounds = PLAUSIBLE.get(unit)
    if bounds is None:
        return None
    number = parse_number(value)
    if number is None:
        return "not a number"
    low, high = bounds
    if number < low or number > high:
        return f"{value} {unit} is outside the physically possible {low:g}-{high:g} {unit}"
    return None

#: Clause markers that mean the number is a clinical statistic, not a device parameter. Measured
#: need for this: without it, "approximately 30% to 50% are at high risk" and "5 L" from a
#: catalogue string were both returned as device specifications, and 30% of summaries produced
#: noise at that rate.
STATISTICS_MARKERS = (
    "patient", "patients", "subject", "subjects", "cohort", "study", "trial", "cases",
    "risk", "incidence", "prevalence", "sensitivity", "specificity", "accuracy",
    "confidence interval", "p =", "p<", "p <", "ci ", "odds ratio", "hazard ratio",
    "compared with", "versus", "vs.", "enrolled", "randomised", "randomized",
    "statistically", "mean", "median", "standard deviation", "follow-up", "adverse event",
    # Clinical response/agreement tables and post-market outcome rates. These phrases describe
    # study results, not physical device settings: K261143's response categories / concordance /
    # weighted kappa, K254255's clinical-performance outputs, and K261444's readmission, reoperation,
    # recurrence, transfusion and mortality rates.
    "concordance", "kappa", "response category", "response criteria", "clinical performance",
    "readmission", "reoperation", "recurrence", "mortality", "transfusion",
    # Statistical association / model-evaluation tables: K262147 correlation/ICC and longitudinal
    # matching rate, K261750 AUC change. "ci:" catches the unhyphenated table form already missed by "ci ".
    "correlation", "matching rate", "auc change", "ci:",
)

#: A demographic table's ``mean ± SD`` is not an engineering tolerance. The ``±`` strong-spec bypass
#: exists for accuracy/tolerance claims; it must not re-admit K262719's Sex/Age/Race/BMI percentages,
#: which the ordinary "mean" statistics marker already identifies.
_MEAN_SD_RE = re.compile(r"\bmean\s*(?:±|\+/-)\s*(?:sd|standard\s+deviation)\b", re.I)

#: Analytical positivity/detection-rate result tables report study outcomes, not device settings.
#: Measured on installed PR2425: K262942 publishes 15 accepted values from LoD positivity tables
#: (e.g. ``Positive Rate``, ``Positive Agreement``, ``100% Detection`` and ``Diluted with positive
#: sample`` interference rows), and K261347 publishes one ``95% positivity`` LoD result. The
#: patterns stay narrow: plain "positive samples" stability storage times, time-to-result, and
#: extraction-buffer volumes are not result percentages and remain available as specifications.
_POSITIVITY_RESULT_RE = re.compile(
    r"positivi\s*ty\b"
    r"|\bpositive\s+(?:rate|agreement|detection)\b"
    r"|\b\d+(?:\.\d+)?\s*%\s*detection\b"
    r"|\bdiluted\s+with\s+(?:positive|negative)\s+sample\b",
    re.I,
)


#: 第 359 轮。目录号/部件号标记：子句里出现它，说明这句话在念产品清单，
#: 即使同句有 patients（「采血管 2 mL…从患者采集标本」）也不能当临床统计丢掉。
#: 实测 K262971：BD Vacutainer 采血管 P/N 367841 (2 mL) · P/N 366643 (10 mL) · P/N 367899 (6 mL)
#: 被 "patient" 标记整句滤掉，spec_counts 记 28 条而当前提取器返回 0 条；
#: K263333 的 "Viral Transport Medium, 3 mL (Copan P/N 330C…)" 同理。
CATALOGUE_RE = re.compile(
    # 尾部不能用 \b：`Cat. No.` 以句点结尾，句点后不是词边界（实测未命中）。用“后面不是字母数字”。
    r"\b(?:P/\s?N|PN|part\s*(?:no\.?|number)|catalog(?:ue)?|cat\.?\s*no\.?|ref\.?|model|models)(?![A-Za-z0-9])",
    re.I,
)


#: 第 362 轮：**`subject device(s)` 是受审器械，不是临床试验的受试者。**
#: 实测 K262933：「The subject device's bench-tested pulse width range of 108–208 µs falls within both
#: predicate ranges」被标记 "subject" 当成临床统计丢掉——那是真实规格。300 份样本里被统计过滤的 883 处中
#: 80 处（14 份文档）是这种写法。
#:
#: 2026-12-31：同样的措辞也写成「the subject of this 510(k) / submission / application / premarket
#: notification」。真实 K263459 的原文是「The SWICS configuration subject of this 510(k) is designed to be
#: compatible with 10 mm laparoscopes and 12 mm trocars」，两条兼容性规格因 regulatory subject 被误丢，
#: 使仅有这两条数值的整份报告变成 0。只去掉明确指向本份监管文书的受审主语；study/trial 的
#: 「subject(s) of ...」和「subjects were enrolled」不匹配，仍按临床统计过滤。
_SUBJECT_DEVICE_RE = re.compile(
    r"\bsubject\s+(?:of\s+(?:this|the)\s+"
    r"(?:510\(k\)|(?:premarket\s+)?(?:notification|submission|application))|devices?\b)",
    re.I,
)


#: 第 366 轮。**单词标记必须整词匹配，不能当子串**。实测（300 份样本被统计过滤的 830 处里）：
#: "trial" 命中 Industrial（`In-dus-trial`），」Probe length 60.9 mm … Probe diameter」整句被丢；
#: "mean" 命中 "is meant to allow … 7 mm maximum advancement"。934 份里误伤 ~2%。
_WORD_MARKERS = tuple(sorted((m for m in STATISTICS_MARKERS if m.isalpha()), key=len, reverse=True))
_WORD_MARKER_RE = re.compile(
    r"(?<![a-z])(?:" + "|".join(re.escape(m) for m in _WORD_MARKERS) + r")(?![a-z])")
_OTHER_MARKERS = tuple(m for m in STATISTICS_MARKERS if not m.isalpha())


def _is_clinical_statistics(clause: str) -> bool:
    lowered = f" {clause.lower()} "
    # 先把「subject device(s)」拿掉再查标记；真正的受试者（"30 subjects were enrolled"）照旧命中 subject。
    lowered = _SUBJECT_DEVICE_RE.sub(" ", lowered)
    if _WORD_MARKER_RE.search(lowered):
        return True
    if _POSITIVITY_RESULT_RE.search(lowered):
        return True
    return any(marker in lowered for marker in _OTHER_MARKERS)


#: Quantities whose unit alone proves nothing. A percentage is a specification when the clause says
#: what it measures ("accuracy of ± 2 %", "relative humidity 30 %"), and is page noise otherwise:
#: measured on 1,802 real summaries, a bare "2 %" / "42 %" / "0 %" run from a form table survived
#: both the statistics and the boilerplate filter. Other quantities (mm, psi, mL/min) carry their own
#: evidence in the unit and need no cue.
AMBIGUOUS_QUANTITIES = frozenset({"percentage"})

#: Words that turn an ambiguous number into a claim about the device.
SPEC_CUES = (
    "accuracy", "tolerance", "±", "+/-", "up to", "maximum", "minimum", " max", " min",
    "range", "capacity", "diameter", "length", "width", "height", "weight", "pressure",
    "temperature", "flow", "rate", "concentration", "humidity", "precision", "resolution",
    "output", "input", "dose", "deliver", "infus", "volume", "speed", "torque", "voltage",
    "current", "power", "frequency", "battery", "cycle", "duration", "exposure", "steriliz",
    "filled", "oxygen", "saturation", "slope", "gradient", "efficiency", "grade", "purity",
)


def _has_spec_cue(clause: str) -> bool:
    lowered = clause.lower()
    return any(cue in lowered for cue in SPEC_CUES)


#: Page furniture and federal-paperwork notices. Measured on K163337 and K223602: "Page 2 of 13"
#: and "DO NOT SEND YOUR COMPLETED FORM TO THE PRA STAFF EMAIL ADDRESS" both yielded parameters
#: ("22.9 cm", "79 h"). They are the two largest junk classes and both are exactly matchable.
BOILERPLATE_MARKERS = (
    # Round 648. **`" of 2"` matched `"output of 220 Watts"`.**
    #
    # Measured 2026-12-10 on `K250657` (`indications`): the clause
    #
    #     Both offer monopolar and bipolar modes at approximately 350 kHz and a maximum power output of
    #     220 Watts.
    #
    # was dropped as page furniture because `"of 2"` is a prefix of `"of 220"` — so a real frequency and a
    # real power output were filtered out by a page-number marker. Every entry here now ends with a space,
    # and the page-number forms carry their own `"page "` prefix (already in the list), so `1 of 12` is still
    # caught while `output of 220` is not.
    "page ", " of 1 ", " of 2 ", " of 3 ", " of 4 ", " of 5 ", " of 6 ", " of 7 ", " of 8 ", " of 9 ",
    "do not send", "omb ", "paperwork reduction", "form approved", "pra ", "expiration date",
    "according to the paperwork", "public reporting burden", "table of contents",
    "confidential", "all rights reserved", "fda form", "cdrh", "rev. ", "version ",
)


def _is_boilerplate(clause: str) -> bool:
    lowered = f" {clause.lower()} "
    return any(marker in lowered for marker in BOILERPLATE_MARKERS)


@dataclass
class Parameter:
    value: str
    unit: str
    quantity: str
    sentence: str
    document: str = ""
    #: Round 725. **Which section the clause came from.**
    #:
    #: Without it the page could not tell a device dimension from a dosing instruction: measured 2026-12-10,
    #: `K231029` reported 337 parameters and 322 of them (concentration 189, time 133) came from
    #: `intended_use` — 「25 mg/mL for 240 min」 is how the product is used, not what it is. They were
    #: displayed under 「厂家自己写的规格」, which is the substitution the founder forbids.
    section: str = ""
    assertion: str = ASSERTION
    #: 第 354 轮（Dot #571）。**这个数值在章节正文里的字符位置**（0 起）。
    #: 页面「原文」区把章节全文放在 <pre> 里，有了它读者能直接找到那一处，
    #: 而不是只能靠段名在 PDF 里搜。实测 K212301：「7 mm」在 indications 正文第 229 字符。
    offset: int = 0
    #: 第 355 轮（Dot #571）。原文里**紧跟在数值后面的型号代码**（同一行内最近的一个），
    #: 例如 K212301 的 `… 5 mm – 13 cm SCD7A13`。这是原文次序，**不是「已确认适用」**；
    #: 页面的措辞必须写明「紧邻」，不能替厂家下适用性结论。
    catalog_hint: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"value": self.value, "unit": self.unit, "quantity": self.quantity,
                "sentence": self.sentence, "document": self.document,
                "section": self.section, "assertion": self.assertion,
                "offset": self.offset, "catalog_hint": self.catalog_hint}


@dataclass
class DeviceSpecs:
    identifier: str
    parameters: list[Parameter] = field(default_factory=list)
    by_quantity: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    document_sections: list[str] = field(default_factory=list)
    rejected: int = 0
    rejected_examples: list[dict[str, str]] = field(default_factory=list)
    #: 第 360 轮：被「临床统计」/「样板文」两个过滤器排除的条数（与 rejected 分开，
    #: rejected 只覆盖「物理上不可能 / 无限定语的裸百分比」，页面的措辞一直如此说明）。
    excluded: int = 0
    excluded_examples: list[dict[str, str]] = field(default_factory=list)
    #: Hits whose surrounding source text is visibly garbled by a broken PDF encoding / OCR layer.
    #: Kept separate from plausible-value rejections and from clinical-statistics / boilerplate exclusions.
    unreadable: int = 0
    unreadable_examples: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"identifier": self.identifier, "count": len(self.parameters),
                "rejected_implausible": self.rejected,
                "rejected_examples": self.rejected_examples[:5],
                "excluded_statistics_boilerplate": self.excluded,
                "excluded_examples": self.excluded_examples[:5],
                "excluded_unreadable": self.unreadable,
                "unreadable_examples": self.unreadable_examples[:5],
                "by_quantity": self.by_quantity,
                "parameters": [p.to_dict() for p in self.parameters[:60]],
                "document_sections": self.document_sections,
                "assertion": ASSERTION}


def normalise_unit(raw: str) -> tuple[str, str] | None:
    token = raw.strip().rstrip(".,")
    compound_key = "".join(token.split()).lower().replace("μ", "µ")
    compound = COMPOUND_UNITS.get(compound_key)
    if compound is not None:
        return compound
    case_sensitive = _CASE_SENSITIVE_UNITS.get(token)
    if case_sensitive is not None:
        return case_sensitive
    # SI grams are lowercase ``g``. A bare uppercase ``G`` immediately after a number in a
    # 510(k) summary is a needle/catheter gauge (21G, 23G, 25G). Lowercasing first erased
    # that distinction and made 21G display as "21 g" in the mass quantity.
    if token == "G":
        return "ga", "gauge"
    return UNITS.get(token.lower())


#: Immediately following slash denominator for compound units.  It is read from the original text
#: after the base-unit regex match; the exponent in ``mW/cm 2`` may be separated by pdftotext.
_COMPOUND_DENOMINATOR = re.compile(r"/\s*[A-Za-zµμ°º]+(?:\s*[23²³])?")


def _clause(text: str, start: int, end: int) -> str:
    """The sentence around a match, trimmed to something a reader can check."""
    left = 0
    for match in SENTENCE_SPLIT.finditer(text, 0, start):
        left = match.end()
    right_match = SENTENCE_SPLIT.search(text, end)
    right = right_match.end() if right_match else len(text)
    clause = " ".join(text[left:right].split())
    clause = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", " ", clause)
    clause = " ".join(clause.split())
    return clause[:400]


_CLAUSE_PUNCTUATION = frozenset(".,;:+-_/()[]%<>=*#~?")
_TECH_SYMBOLS = frozenset("µ°±×÷≤≥≈∞√ΩωαβγδθλπσΔ™®")

#: Common words that show up after undoing the +29 printable-ASCII font shift used by broken 510(k)
#: ToUnicode maps.  A clause is checked only for **distinct recalled words**, never for numbers: a normal
#: numeric token such as ``127`` can shift to ``NOT`` by coincidence.  Two independent English words in
#: the same clause are strong evidence that the clause contains a shifted-font stretch.
_SHIFTED_FONT_WORDS = frozenset("""
    accordance adjustable air and are as at beam been braking brightness but by
    can class component computed configuration continuous control cooling current
    depth device devices diode family foot for format front has have height
    image in is laser length level loads made medical modality name net non
    not number of on operating or output over performance power predicate pressure
    product pulse rate reference regulation safety same seat security single
    plasma samples size specifies specification stability stepping stored study subject support
    temperature term the therapy this through time to tolerance tomography type use used using verified
    was we weight width with within
    com contact director gmail mail manager north person primary road secondary suite tech technology tel title
""".split())
_SHIFTED_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9\\]{2,}(?![A-Za-z0-9])")
#: Operator-like printable glyphs used as letter substitutes by encoded symbol streams.  Ordinary
#: scientific signs (``± × ° µ %``) are not treated as a stream unless they dominate the whole clause.
_ENCODED_OPERATOR_CHARS = frozenset("=$%!&+@?><[]{}|~^`\\")
_CAESAR3_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9])[A-Z]{3,}(?![A-Za-z0-9])")
#: Additional common English words measured in +3 shifted-font clauses but not yet in the shared
#: +29 lexicon. K261143's measurand table contains ``ZLWK ... VHSDUDWLRQ RI`` ("with ...
#: separation of") around a readable ``19.6-44.5 m/z`` value. With only ``with`` recalled, the
#: two-word threshold was missed and the m/z value was published; reversing ``VHSDUDWLRQ`` recalls
#: ``separation`` and makes the mixed clause recognisable without touching the +29 detector.
_CAESAR3_EXTRA_WORDS = frozenset({"separation"})
#: Non-ASCII glyphs that are normal in scientific specs, dimensions, fractions, names or typesetting.
#: These are excluded when measuring a *local* corruption island.  In particular ``Ö`` is the broken-font
#: multiplication surrogate in K260616's dimensions, ``Ø/½/¼`` are real wheel dimensions in K262556, and
#: superscripts/ordinals/middle dots are normal units and brand names.  They remain counted by the older
#: whole-clause noise rule exactly as before; this set only governs the localized detector below.
_LOCAL_LEGIT_NONASCII = frozenset(_TECH_SYMBOLS) | frozenset("ØøÖ½¼¾²³¹ºª·’‘“”–—…¸")


def _shifted_font_words(clause: str) -> set[str]:
    """Distinct common English words recovered by reversing a +29 shift on alphabetic tokens.

    This is a *withholding* detector, not OCR recovery: it never edits the displayed source sentence or
    adds a decoded value. Pure numeric tokens are ignored. Tokens retain backslashes because the encoded
    lowercase ``y`` maps onto ``\\\\`` (e.g. ``VWDELOLW\\\\`` recalls ``Stability``); splitting it off lost
    the whole word. One accidental short-code hit is possible, so callers require at least two distinct
    words before treating the clause as mixed shifted-font text.
    """
    found: set[str] = set()
    for token in _SHIFTED_TOKEN_RE.findall(str(clause or "")):
        if not any(ch.isalpha() for ch in token):
            continue
        decoded = _shift_chars(token)
        if not (len(decoded) >= 3 and decoded.isalpha()):
            continue
        word = decoded.lower()
        if word in _SHIFTED_FONT_WORDS and word != token.lower():
            found.add(word)
    return found


def _caesar3_font_words(clause: str) -> list[str]:
    """Common words recalled by reversing the +3 uppercase font shift, preserving repeats.

    This is another broken-ToUnicode family, distinct from the +29 shift above.  A single recalled
    token can be an ordinary model code or acronym (``DQG``, one ``ZLWK``), so callers require at
    least two recalled occurrences before withholding.  K262080's mixed table/paragraph clause
    contains two ``ZLWK`` tokens, both decoding to ``with``; the rest of that sentence looks readable.
    """
    found: list[str] = []
    for token in _CAESAR3_TOKEN_RE.findall(str(clause or "")):
        decoded = "".join(chr(ord(ch) - 3) if "A" <= ch <= "Z" else ch for ch in token).lower()
        if (
            len(decoded) >= 3
            and decoded.isalpha()
            and decoded != token.lower()
            and decoded in (_SHIFTED_FONT_WORDS | _CAESAR3_EXTRA_WORDS)
        ):
            found.append(decoded)
    return found


def _localized_symbol_noise_reason(text: str) -> str:
    """Find a dense corrupt island inside an otherwise readable clause.

    K253508 mixes readable tensile-strength rows with ``^ƚ v P Z Ĩ P ] v P H í ð DW``; K261293 appends
    garbage contact/control glyphs after valid battery and operating-condition statements; K261740's
    LED table contains the symbol stream ``# $ %&'(!&) "*``; K260356 prefixes its frequency with
    ``î ô Ŭ, Ì``.  Whole-clause noise ratios are diluted by the readable parts and some islands have
    fewer than eight bad glyphs.

    A window is contiguous whitespace tokens with 20..220 non-space characters.  At least four hard
    glyphs and a hard-glyph share of at least 8% identify the islands above.  Scientific signs,
    dimension/fraction glyphs and typographic punctuation listed in ``_LOCAL_LEGIT_NONASCII`` are not
    hard noise, so the legal symbols in K260616/K262556/K263313 stay readable.
    """
    tokens = str(text or "").split()
    metrics: list[tuple[int, int]] = []
    for token in tokens:
        hard = 0
        for ch in token:
            if ch.isspace():
                continue
            if ord(ch) < 128:
                if not ch.isalnum() and ch not in _CLAUSE_PUNCTUATION:
                    hard += 1
            elif ch not in _LOCAL_LEGIT_NONASCII:
                hard += 1
        metrics.append((len(token), hard))
    for start in range(len(metrics)):
        length = 0
        hard_total = 0
        for width, hard in metrics[start:]:
            length += width
            hard_total += hard
            if length > 220:
                break
            if length >= 20 and hard_total >= 4 and hard_total / length >= 0.08:
                return "garbled text: localized symbol corruption"
    return ""


def _unreadable_clause_reason(clause: str) -> str:
    """Name visibly garbled source clauses so numeric hits in them are not published as specs.

    Production 2026-12-31: K253095's "3 L", K260641's "4 %" and K261565's "6 ms" came from clauses made of
    broken font/OCR characters. A PDF can poison the text around a number while leaving its digits readable.
    The rules below deliberately target gross corruption, not unusual scientific notation:

    * dense unrecognised symbols (mojibake and broken tables);
    * encoded symbol streams: glyph maps can replace most letters with operators such as ``=<>?@$%!&+``.
      K261816's Office footer (71 operator glyphs in 267 non-space chars) still published ``1 W``;
      K252918's corrupted breast-size line (9 in 35) published ``65 mm``. Require at least 20 non-space
      characters, at least 8 operator glyphs, and an operator share >=24%. The next-highest accepted
      clause in the effective 175-report corpus was 15.4%, leaving a wide separation;
    * long runs of single letters separated by spaces (a broken glyph map);
    * font separators glued to several words (the +29-shift family before decoding, e.g. ``=WITH``);
    * two or more distinct common English words recalled by reversing +29 on clause tokens, catching
      mixed clauses such as K260664 where a shifted fragment follows readable-looking values, and
      administrative/contact vocabulary such as the K263063 block ``%DQQRFN 6XLWH ... &RQWDFW``;
    * substitution-coded word fragments: broken PDF maps can turn letters into digits and punctuation,
      leaving very short alphabetic runs with few vowels. K262765's later pages show this family: only
      ``2`` is a readable parameter-looking value, in clauses such as ``iBp2 `2bmHiX``. The guard needs
      at least five alphabetic runs, >=55% of them at most two letters, and vowels (including y) at most
      26% of letters. It then requires either a backtick/brace marker from the broken glyph map, or the
      extreme fragment-only shape (at least six runs, longest at most two letters, no unknown symbols)
      with at least two question marks standing in for letters. The second arm deliberately excludes
      ordinary compact dimensions/model codes (``137mm x125mm x 94mm JN - 163B``) and unit tables such
      as ``M -130, M -180A:3J/cm 2 M -300`` that otherwise have the same fragment shape.
    * fragmented spaced-letter ciphers: another broken font map separates most letters but leaves
      short adjacent fragments and stray glyph punctuation. K260769 still published 11 voltage/time/
      volume values from clauses such as ``H YLFH $ S S 7 K H 0 & X WLOL]H``. The existing rule misses
      them because only 58–71% of alphabetic runs are single letters. Require at least 30 runs, >=95%
      uppercase letters, >=55% single-letter runs, >=80% runs at most two letters, mean run length
      <=2, vowels (including y) <=22%, and at least one unrecognised glyph. These thresholds leave all
      other 1,970 accepted parameters in the frozen 175-report replay unchanged.
    * inverted punctuation (``¡``/``¿``) in the official English summary text: K260230's short bench
      fragments such as ``1.067mA @500 ¡ Interrupted:`` still published five current values. The
      inverted glyph is font/OCR mojibake here, not sentence punctuation; no accepted clause in the
      effective 175-report corpus contains either glyph;
    * repeated +3 Caesar-shifted common words: K262080's long, partly readable performance clause
      contains ``ZLWK`` twice (``with``). Reversing +3 on uppercase tokens recovers words already in
      ``_SHIFTED_FONT_WORDS``; require at least two recalled occurrences, leaving the single-token
      clauses in K260547/K261143 untouched;
    * substitution streams that use five or more closing braces as letter separators: K263602 puts a
      long readable plate-length prefix before ``} Z o } l ] v ...``. Whole-clause noise ratios are
      diluted by the prefix, but ten ``}`` glyphs identify the corrupt suffix. Single opening braces
      in ordinary punctuation (K260354) remain readable; no other accepted effective clause has five
      closing braces.
    * dense local corruption islands inside mixed readable clauses: K253508's encoded tensile rows,
      K261293's garbage footer after battery/operating values, K261740's LED symbol stream
      ``# $ %&'(!&) "*`` and K260356's ``î ô Ŭ, Ì`` prefix. A whitespace-token window of 20..220
      non-space chars needs at least four hard glyphs and an 8% hard-glyph share. Normal scientific
      signs, dimensions/fractions (``Ø Ö ½ ¼ ² ³ º``), brand middle dots and curly punctuation are
      excluded from hard noise, so legitimate symbol-heavy tables do not trigger.

    Returns a reason, or ``""`` for clauses that pass. This is a display/extraction guard, not OCR recovery;
    decoded text should be supplied to the extractor whenever the source can be recovered.
    """
    text = " ".join(str(clause or "").split())
    chars = [ch for ch in text if not ch.isspace()]
    noise = 0
    for ch in chars:
        if ord(ch) < 128:
            if ch.isalnum() or ch in _CLAUSE_PUNCTUATION:
                continue
            noise += 1
        elif ch not in _TECH_SYMBOLS:
            noise += 1
    if noise >= 8 and noise / len(chars) >= 0.08:
        return "garbled text: unrecognised symbol noise"
    operator_count = sum(ch in _ENCODED_OPERATOR_CHARS for ch in chars)
    if len(chars) >= 20 and operator_count >= 8 and operator_count / len(chars) >= 0.24:
        return "garbled text: encoded symbol stream"
    # Unit suffixes such as ``10s`` / ``24VDC`` are part of a numeric token, not spaced letters.
    words = re.findall(r"(?<![A-Za-z0-9])[A-Za-z]+(?![A-Za-z0-9])", text)
    if len(words) >= 5 and sum(len(word) == 1 for word in words) / len(words) >= 0.85:
        return "garbled text: spaced-letter glyph encoding"
    glued = re.findall(r"[A-Za-z]+=|=[A-Za-z]+", text)
    alpha_words = re.findall(r"[A-Za-z]+", text)
    if len(glued) >= 3 and alpha_words and len(glued) / len(alpha_words) >= 0.18:
        return "garbled text: font-encoded word separators"
    if len(_shifted_font_words(text)) >= 2:
        return "garbled text: shifted-font words"
    alpha_runs = re.findall(r"[A-Za-z]+", text)
    if len(alpha_runs) >= 5:
        short_fraction = sum(len(word) <= 2 for word in alpha_runs) / len(alpha_runs)
        letters = "".join(alpha_runs).lower()
        vowel_fraction = sum(ch in "aeiouy" for ch in letters) / len(letters)
        if short_fraction >= 0.55 and vowel_fraction <= 0.26:
            rare_glyph = any(ch in "`{}" for ch in text)
            fragment_only = (
                len(alpha_runs) >= 6
                and max(len(word) for word in alpha_runs) <= 2
                and noise == 0
                and text.count("?") >= 2
            )
            if rare_glyph or fragment_only:
                return "garbled text: substitution-coded word fragments"
    if len(alpha_runs) >= 30:
        letters_raw = "".join(alpha_runs)
        letters = letters_raw.lower()
        single_fraction = sum(len(word) == 1 for word in alpha_runs) / len(alpha_runs)
        short_fraction = sum(len(word) <= 2 for word in alpha_runs) / len(alpha_runs)
        mean_length = len(letters_raw) / len(alpha_runs)
        uppercase_fraction = sum(ch.isupper() for ch in letters_raw) / len(letters_raw)
        vowel_fraction = sum(ch in "aeiouy" for ch in letters) / len(letters)
        if (
            noise >= 1
            and uppercase_fraction >= 0.95
            and single_fraction >= 0.55
            and short_fraction >= 0.80
            and mean_length <= 2.0
            and vowel_fraction <= 0.22
        ):
            return "garbled text: fragmented spaced-letter cipher"
    if "¡" in text or "¿" in text:
        return "garbled text: inverted punctuation mojibake"
    if len(_caesar3_font_words(text)) >= 2:
        return "garbled text: +3 shifted-font words"
    if text.count("}") >= 5:
        return "garbled text: encoded brace fragments"
    local = _localized_symbol_noise_reason(text)
    if local:
        return local
    return ""


#: 子句里出现这些词时，mm/cm 这类长度单位说的是**直径**（管径、外径），不是长度。
# O.D. 尾巴是点，`\b` 在句点后不成立（实测 O.D. of 4.5 mm 未命中）——用前后非字母代替。
_DIAMETER_CUE = re.compile(r"\b(?:diameters?|diam\.?)\b|(?<![a-z])o\.?d\.?(?![a-z])|Ø|⌀", re.I)


#: 型号/目录号形状：字母开头、含数字（SCD7A13, SCG7AA, SIG45AV …）。
_CATALOG_RE = re.compile(r"(?<![A-Za-z0-9])([A-Z]{2,}[A-Z0-9\-]*[0-9][A-Z0-9\-]*)")


def _catalog_after(text: str, end: int) -> str:
    """`13 cm SCD7A13` → "SCD7A13"：数值之后、同一行里最近的型号代码。没有就空串。"""
    tail = text[end:end + 80]
    cut = tail.find("\n")
    if cut != -1:
        tail = tail[:cut]
    hit = _CATALOG_RE.search(tail)
    return hit.group(1) if hit else ""


#: Uppercase tokens that are only labels/model fragments in the measured summaries, never units.
#: Returning ``None`` from ``normalise_unit()`` for every bare M/S/H broke the existing garbled-text
#: and compact-unit diagnostics, so recognition stays in normalise_unit; this guard instead uses the
#: original match context before a candidate enters accounting. Measured accepted false positives
#: on installed PR2425 fixed here: ``Class 1M``, model ``DC0 8M``, ``M -300`` after the compact
#: ``J/cm 2`` exponent, ``MG-012`` rows,
#: ``ASTM D6319 -19 S`` / ``-10 S``, split words ``S ame`` / ``S UBSTANTIAL``, ``RTM 780 H``,
#: model ``CR6-45NM``, ``Classification Number Sec 870.2700`` and ``40 CT scans``.
def _is_model_or_label_token(text: str, match: re.Match[str], raw_unit: str) -> bool:
    attached = match.end("value") == match.start("unit")
    after = text[match.end("unit"):match.end("unit") + 40]
    before = text[max(0, match.start() - 100):match.start()]
    prev = re.search(r"([A-Za-z0-9]+)\s*$", before)
    prev_word = prev.group(1) if prev else ""
    if raw_unit == "M":
        if attached and re.search(r"\bclass\s*$", before, re.I):
            return True
        if attached and re.fullmatch(r"[A-Z]{1,}\d+", prev_word):
            return True
        return bool(re.match(r"\s*-\s*\d", after))
    if raw_unit == "MG":
        return bool(re.match(r"\s*-\s*\d", after))
    if raw_unit == "H":
        return bool(
            prev_word.isupper() and prev_word.isalpha() and len(prev_word) >= 2
            and re.match(r"\s*(?:-[^-]|[A-Z]{2,}\b)", after)
        )
    if raw_unit == "S":
        if "ASTM" in before[-55:]:
            return True
        following = after.lstrip()
        return bool(re.match(r"ame(?:\s|$)", following) or following.startswith("UBSTANTIAL"))
    if raw_unit == "NM":
        return bool(attached and before.endswith("-") and len(before) >= 2 and before[-2].isalnum())
    if raw_unit == "Sec":
        return bool(
            re.match(r"\s*\d", after)
            and any(cue in before.lower() for cue in ("classification", "cfr", "regulation"))
        )
    if raw_unit == "CT":
        return bool(re.match(r"\s*scans?\b", after, re.I))
    return False


def extract_parameters(text: str, *, document: str = "",
                       diagnostics: dict[str, Any] | None = None) -> list[Parameter]:
    """Every *plausible* number-with-unit in the text, each carrying the clause it came from.

    ``diagnostics`` collects what was dropped and why, so a caller can report "found 61, kept 40,
    rejected 21 as impossible" instead of quietly returning a shorter list. A silent filter is
    indistinguishable from a source that had less to say.
    """
    if not text:
        return []
    found: list[Parameter] = []
    seen: set[tuple[str, str, str]] = set()
    rejected = 0
    examples: list[dict[str, str]] = []
    excluded_statistics = 0
    excluded_boilerplate = 0
    excluded_examples: list[dict[str, str]] = []
    unreadable = 0
    unreadable_examples: list[dict[str, str]] = []
    for match in PATTERN.finditer(text):
        raw_unit = match.group("unit")
        if _is_model_or_label_token(text, match, raw_unit):
            continue
        suffix = _COMPOUND_DENOMINATOR.match(text, match.end())
        mapped = normalise_unit(raw_unit + suffix.group(0)) if suffix else normalise_unit(raw_unit)
        if mapped is None and suffix:
            # Only the measured compound spellings above are reclassified in this change. Unknown
            # slash forms keep their previous base-unit path rather than silently changing the
            # rejected/statistics/unreadable accounting of unrelated clauses.
            mapped = normalise_unit(raw_unit)
        if not suffix and mapped is not None and mapped[1] == "length":
            power = _TRAILING_POWER.match(text, match.end())
            exponent = (power.group("caret") or power.group("plain")) if power else None
            if exponent is not None:
                mapped = _POWERED_UNITS.get((mapped[0], exponent), mapped)
            elif mapped[0] == "m" and _SPLIT_MILLIMETRE.match(text, match.end()):
                mapped = ("mm", "length")
        if mapped is None:
            continue
        unit, quantity = mapped
        value = match.group("value")
        clause = _clause(text, match.start(), match.end())
        # 第 351 轮（Dot #571）。**量不能只看单位**：`7 mm in diameter` 是血管直径，
        # 不是长度。实测 K212301（Sonicision 7）页面把「up to and including 7 mm in diameter」
        # 与「13 cm device」全归成 length（20 条 100% length），读者分不清哪个是管径。
        if quantity == "length" and _DIAMETER_CUE.search(clause):
            quantity = "diameter"
        # "± 2 %" is a tolerance whether or not the same clause also says "accuracy". Without this
        # precedence a tolerance line is thrown away by the statistics filter, which lists
        # "accuracy" because diagnostic-accuracy studies quote it as an outcome.
        strong_spec = (
            any(mark in clause for mark in ("±", "+/-", "tolerance"))
            and not _MEAN_SD_RE.search(clause)
        )
        catalogue = bool(CATALOGUE_RE.search(clause))
        if not strong_spec and not catalogue and _is_clinical_statistics(clause):
            # A percentage with a p-value beside it is a result, not a specification.
            # 第 360 轮：不再「悄悄丢掉」——计数并留样例（诊断用，不计入 rejected）。
            excluded_statistics += 1
            if len(excluded_examples) < 8:
                excluded_examples.append({"value": value, "unit": unit,
                                          "why": "clinical statistics marker in the clause",
                                          "sentence": clause[:200]})
            continue
        if _is_boilerplate(clause):
            # Page furniture and OMB notices produce confident-looking numbers that are not specs.
            excluded_boilerplate += 1
            if len(excluded_examples) < 8:
                excluded_examples.append({"value": value, "unit": unit,
                                          "why": "boilerplate / page furniture",
                                          "sentence": clause[:200]})
            continue
        why = implausibility(value, unit)
        if why:
            rejected += 1
            if len(examples) < 8:
                examples.append({"value": value, "unit": unit, "why": why,
                                 "sentence": clause[:200]})
            continue
        if quantity in AMBIGUOUS_QUANTITIES and not _has_spec_cue(clause):
            # A bare percentage with nothing saying what it measures is a form field, not a spec.
            rejected += 1
            if len(examples) < 8:
                examples.append({"value": value, "unit": unit,
                                 "why": "percentage with no specification cue in the clause",
                                 "sentence": clause[:200]})
            continue
        # "0.014 inch" and "0.014 in" are the same claim; dedupe on the normalised triple.
        key = (value, unit, clause[:80])
        if key in seen:
            continue
        seen.add(key)
        garbled_reason = _unreadable_clause_reason(clause)
        if garbled_reason:
            unreadable += 1
            if len(unreadable_examples) < 8:
                unreadable_examples.append({"value": value, "unit": unit,
                                            "why": garbled_reason, "sentence": clause[:200]})
            continue
        found.append(Parameter(value=value, unit=unit, quantity=quantity,
                               sentence=clause, document=document,
                               offset=match.start(),
                               catalog_hint=_catalog_after(text, match.end())))
        if len(found) >= MAX_PARAMETERS:
            break
    if diagnostics is not None:
        diagnostics["rejected"] = rejected
        diagnostics["rejected_examples"] = examples
        diagnostics["excluded_statistics"] = excluded_statistics
        diagnostics["excluded_boilerplate"] = excluded_boilerplate
        diagnostics["excluded_examples"] = excluded_examples
        diagnostics["excluded_unreadable"] = unreadable
        diagnostics["unreadable_examples"] = unreadable_examples
    return found


#: Sections most likely to state a parameter. ``device_description`` is the manufacturer's own
#: description; the others give the operating context. Reading only these keeps a number from an
#: unrelated boilerplate paragraph out of the result.
#:
#: Round 647. **Two sections that carry most of the numbers were missing.**
#:
#: Measured 2026-12-10 on `K133006` (a laser system): `device_description` holds 3 values
#: (`980nm`, `1064nm`, `1470nm`) and `intended_use` holds **26** (`810nm`, `808nm`, …) — and the page showed
#: no specification block at all, because `intended_use` was not in this tuple. Across the corpus, 12,577 of
#: 44,632 summaries with sections contain a value with a physical unit; only the ones whose numbers happened to
#: land in these six section names were ever read.
#:
#: `performance_data` matters more than its name suggests: it is where a manufacturer states the measured
#: bench results (burst pressure, flow rate, tensile strength), which is exactly what 「公开技术参数」 asks for.
#: The risk of adding it — statistical counts read as specifications — is bounded by `extract_parameters`,
#: which already rejects values that are physically impossible and reports how many it dropped.
SPEC_SECTIONS = ("device_description", "intended_use", "indications", "performance_data",
                 "bench_testing", "principles_of_operation",
                 # Round 740. **`sterilization` was excluded and it states real device limits.**
                 #
                 # Measured 2026-12-10 on the 27,614 documents with no parameters: 3,001 sampled, and the excluded
                 # section that most often carries a number-with-unit is `sterilization` (101 of them). Running the
                 # extractor on that section alone yields parameters for **754** documents — `270 °F`, `13,860 s`,
                 # `0.77 mm`, `118.6 L` — values the manufacturer states about the device.
                 #
                 # Deliberately **not** added: `substantial_equivalence` (153) and `predicate_comparison` (54). Those
                 # numbers describe the *predecessor*; folding them in would attribute another device's parameters
                 # to this one, which is the substitution the founder forbids.
                 #
                 # Round 800 (EVOLUTION-002 R95). **R94 blamed 区间写法; the real cause was this whitelist.**
                 # 510(k) summaries head their spec sections `technological_characteristics` (11 sections in the
                 # archived corpus) and `performance_testing` (45) - neither name was here, so the whole document
                 # yielded 0 parameters no matter what notation it used. Measured on K262080: section names are
                 # indications_for_use / substantial_equivalence / predicate_device / technological_characteristics /
                 # clinical_studies, and `extract_parameters` over that text finds **8 values** the section filter
                 # had been discarding.
                 "specifications", "technical_description", "measurand", "sterilization",
                 "technological_characteristics", "performance_testing",
                 # Round 801 (EVOLUTION-002 R96). indications was on the list but 510(k) summaries write
                 # indications_for_use - the same statement under a different heading. Measured on 10 documents
                 # whose only parseable numbers sat in non-own sections: adding this alias recovers values in 1 of
                 # them (K260431, 3 values) and leaves the other 9 at 0, because their numbers belong to the
                 # **predicate device**. That distinction is the point: the alias is our device's indications, the
                 # predicate sections stay out.
                 "indications_for_use")

def specs_from_sections(identifier: str, sections: Mapping[str, str]) -> DeviceSpecs:
    result = DeviceSpecs(identifier=identifier)
    for name, body in sections.items():
        if not body:
            continue
        if not any(key in name.lower() for key in SPEC_SECTIONS):
            continue
        result.document_sections.append(name)
        diagnostics: dict[str, Any] = {}
        found = extract_parameters(body, document=identifier, diagnostics=diagnostics)
        # Round 725. Tag each value with the section it came from. `extract_parameters` only knows the body it
        # was handed, so the section name is known here and nowhere else — which is why it was missing.
        for parameter in found:
            parameter.section = name
        result.parameters.extend(found)
        result.rejected += int(diagnostics.get("rejected") or 0)
        result.rejected_examples.extend(diagnostics.get("rejected_examples") or [])
        result.excluded += (int(diagnostics.get("excluded_statistics") or 0)
                            + int(diagnostics.get("excluded_boilerplate") or 0))
        result.excluded_examples.extend(diagnostics.get("excluded_examples") or [])
        result.unreadable += int(diagnostics.get("excluded_unreadable") or 0)
        result.unreadable_examples.extend(diagnostics.get("unreadable_examples") or [])
    grouped: dict[str, list[dict[str, Any]]] = {}
    for parameter in result.parameters:
        grouped.setdefault(parameter.quantity, []).append(parameter.to_dict())
    # Round 724. **The 20-per-quantity cap deleted 282 of `K231029`'s 337 values before any page saw
    # them.** Measured 2026-12-10: `count=337` but the groups summed to 55 (9 + 4 + 20 + 20 + 2). The
    # page then took 6 per group and 8 groups, so a device with 337 public parameters displayed five
    # numbers. Truncation belongs where the reader is — the page can page or collapse. The data layer
    # keeps what was extracted.
    result.by_quantity = {key: value[:600] for key, value in grouped.items()}
    result.rejected_examples = result.rejected_examples[:8]
    result.excluded_examples = result.excluded_examples[:8]
    result.unreadable_examples = result.unreadable_examples[:8]
    return result


__all__ = [
    "ASSERTION",
    "DeviceSpecs",
    "NON_NUMERIC_UNITS",
    "PLAUSIBLE",
    "Parameter",
    "SPEC_SECTIONS",
    "UNITS",
    "extract_parameters",
    "implausibility",
    "normalise_unit",
    "parse_number",
    "specs_from_sections",
]
