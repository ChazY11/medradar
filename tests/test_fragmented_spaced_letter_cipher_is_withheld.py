"""Spaced-letter cipher text left by a broken PDF glyph map is not a device specification."""
from __future__ import annotations

from medradar.radar import specs


WHY = "garbled text: fragmented spaced-letter cipher"
BACKSLASH = chr(92)

# Real K260769 clauses accepted before this guard. Keep the corrupted source untouched; only withhold
# numeric hits from it. These contain a literal backslash and stray punctuation from the glyph map.
K260769_SHORT = (
    "UD " + BACKSLASH + "V ,W LV LQ WH Q G H G IR U X VH LQ FOLQ LFD O H Q YLUR Q P H Q WV D Q G LV "
    "Q R W LQ WH Q G H G IR U VX UJ LFD O D S S OLFD WLR Q V ,Q G LF DWLR Q V IR U 8 V H 7 K H 0 & 3 R UWD E OH ;"
)
K260769_VOLUME = (
    ",3 ,G H Q WLFD O WR S UH G LFD WH ,P D J H 3 UR FH VVLQ J = R R P E ULJ K WQ H VV FR Q WUD VW H WF = "
    "R R P E ULJ K WQ H VV FR Q WUD VW H WF ,G H Q WLFD O WR S UH G LFD WH & R Q Q H FWLYLW"
    + BACKSLASH + " 2 S WLR Q V :"
)


def test_real_k260769_spaced_cipher_voltage_clause_is_withheld():
    diagnostics: dict = {}
    assert specs.extract_parameters(K260769_SHORT, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 1
    assert diagnostics["rejected"] == 0
    assert diagnostics["excluded_statistics"] == 0
    assert diagnostics["excluded_boilerplate"] == 0
    assert {item["why"] for item in diagnostics["unreadable_examples"]} == {WHY}


def test_real_k260769_spaced_cipher_volume_clause_is_withheld():
    diagnostics: dict = {}
    assert specs.extract_parameters(K260769_VOLUME, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 1
    assert {item["why"] for item in diagnostics["unreadable_examples"]} == {WHY}


def test_compact_milliamps_unit_table_without_cipher_shape_remains_readable():
    text = " ".join(f"{index} mA" for index in range(1, 32))
    diagnostics: dict = {}
    found = specs.extract_parameters(text, diagnostics=diagnostics)
    assert len(found) == 31
    assert diagnostics["excluded_unreadable"] == 0


def test_legitimate_short_fragments_from_ocr_spacing_are_not_all_uppercase_cipher():
    text = (
        "Display D imension 28 mm (L) × 29 mm (W) 42 mm (L) × 34 mm (W) "
        "i.Voice N/A Enable ii."
    )
    diagnostics: dict = {}
    found = specs.extract_parameters(text, diagnostics=diagnostics)
    assert ("28", "mm") in [(item.value, item.unit) for item in found]
    assert diagnostics["excluded_unreadable"] == 0
