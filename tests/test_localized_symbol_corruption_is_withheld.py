"""A dense corrupt island inside a readable clause must withhold that clause's numeric hits."""
from __future__ import annotations

import pytest

from medradar.radar import specs


LOCAL_WHY = "garbled text: localized symbol corruption"

# Real effective K253508 clause (capped at 400 chars by the page extractor). Readable ASTM rows
# surround encoded symbol/fragment rows.
K253508_MIXED_SYMBOLS = (
    "min 0.05 mm Same Freedom of pinholes Meets ASTM D5151 and ASTM D6319 AQL 2.5 Meets ASTM D5151 "
    "and ASTM D6319 Same Meet s ASTM D6319 -10 Meet s ASTM D6319 -19 Tensile Strength Before Aging "
    "H Physical Properties Tensile Strength Before Aging H 14 MPa d v ] o ^ƚ v P Z Ĩ P ] v P H í ð DW "
    "14 MPa Tensile Strength After Aging H 14 MPa Same Elongation Before Aging H ñ ì ì 9 Elongation "
    "After Aging H ð ì ì "
)

# Real effective K261293 clause: readable battery/operating conditions followed by a hard-glyph tail.
K261293_BATTERY_GARBLED_TAIL = (
    "Battery life Around 1000 tests Over 800 continuous tests v.Operating condition "
    "50-104°F(10-40°C) <90% RH 50-104°F(10-40°C) 20 -85% RH 30076 e . ý â T e . \\ J ¾ Â ô ' a 8 & Tel :"
)

# Real effective K261740 clause: readable optical/electrical specifications with an LED symbol stream.
K261740_LED_SYMBOL_STREAM = (
    "Pixel pitch (WFSLO ) 20microns Range of focus -10D to +4D -12 D to +15 D -8 D to +8 D with "
    "Ultra Widefield Lens Similar Minimum pupil size 4mm 2.5 mm (non -mydriatic use) Similar Light "
    "sources infrared SLED (820 -880nm) infrared SLED (760 -800nm) infrared LED (940nm) "
    "# $ %&'(!&) \"* white LED (440 -650 nm), blue LED (440 -475nm) a green LED Similar Imaging "
    "modalities IR reflectance and IR phase con"
)

K260356_GARBLED_PREFIX = "C î ô Ŭ, Ì N/A 24 - 36 kHz Similar to RD ."


@pytest.mark.parametrize(
    "clause",
    (
        K253508_MIXED_SYMBOLS,
        K261293_BATTERY_GARBLED_TAIL,
        K261740_LED_SYMBOL_STREAM,
        K260356_GARBLED_PREFIX,
    ),
)
def test_real_mixed_clauses_with_dense_symbol_islands_are_withheld(clause: str):
    assert specs._unreadable_clause_reason(clause) == LOCAL_WHY


def test_extraction_reports_the_localized_symbol_guard_as_unreadable():
    diagnostics: dict = {}
    assert specs.extract_parameters("Device length 25 mm with @ $ & ! garbage.", diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 1


@pytest.mark.parametrize(
    "clause",
    (
        # Real readable dimension table uses Ö as a multiplication surrogate.
        "835mm Ö 630mm Ö 652mm 598mm Ö 590.5mm Ö 514.85mm",
        # Real readable wheel/castor dimensions use diameter and fraction glyphs.
        "Rear Wheel Ø555 x 27mm (22 x 1 ) Ø330 x 40 mm (13 x 1½ ) Front Castor Ø150 x 30 mm (6 x 1¼ )",
        # Real readable irradiance table uses Ø and superscripts.
        "Laser Irradiance (mW/cm 2 ) Ø 5 mW/cm 2 Ø 5 mW/cm 2 Ø 6.00 J/cm² ±5%.",
        # Real readable permeation statement uses micro and superscript signs.
        "The cumulative permeation was 0.00 µg/cm² at 30 minutes, 0.26 µg/cm² at 60 minutes and 516.00 µg/cm² at 240 minutes.",
        # Curly punctuation, fractions and ordinals in ordinary prose are not corrupt islands.
        "The proposed device’s fluence ranges from 1.52 to 38.2 J/cm² at 1064nm; 32ºF to 104ºF, ½ and ¾ scale.",
    ),
)
def test_legitimate_scientific_and_typographic_glyphs_do_not_trigger_local_rule(clause: str):
    assert specs._localized_symbol_noise_reason(clause) == ""
    assert specs._unreadable_clause_reason(clause) == ""


def test_local_rule_requires_at_least_four_hard_glyphs_in_a_twenty_character_window():
    assert specs._localized_symbol_noise_reason("short @ $ text") == ""
    assert specs._localized_symbol_noise_reason("x @ $ & only three hard glyphs here") == ""
    assert specs._localized_symbol_noise_reason("x @ $ & ! four hard glyphs in this window") == LOCAL_WHY
