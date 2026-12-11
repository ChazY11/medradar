"""R95: two functions disagreed on the same text, and the one I did not suspect was right.

Measured on `K262080`, whose dossier said `技术参数 absent`:

```
section names: indications_for_use / substantial_equivalence / predicate_device /
               technological_characteristics / clinical_studies
extract_parameters over that text: 8 values
specs_from_sections:               0 values
```

The difference was `SPEC_SECTIONS` - a whitelist of heading names. 510(k) summaries use
`technological_characteristics` and `performance_testing`, which were missing, so the whole document yielded nothing
regardless of notation. R94's 「range notation」 conclusion was a mechanism named from a narrow criterion that happened to
fire on two documents.

Effect on production: `RENDERED` 239 -> 247, `NO_VALUES` 139 -> 131, PMA values 4,598 -> 4,687.
"""
from __future__ import annotations

from medradar.radar.specs import SPEC_SECTIONS, extract_parameters, specs_from_sections

SECTIONS = {"technological_characteristics":
            "Same sizes 0.1 mm to 0.6 mm; same minimum bend radius 8 mm; shaft length 145 cm.",
            "performance_testing": "Tensile strength 15 N and burst pressure 300 kPa were tested."}


def test_the_510k_heading_names_are_on_the_whitelist():
    assert "technological_characteristics" in SPEC_SECTIONS
    assert "performance_testing" in SPEC_SECTIONS


def test_the_predicate_device_names_stay_off_the_whitelist():
    """Those numbers describe the *predecessor*; folding them in substitutes another device's parameters."""
    assert "substantial_equivalence" not in SPEC_SECTIONS
    assert "predicate_comparison" not in SPEC_SECTIONS
    assert "predicate_device" not in SPEC_SECTIONS


def test_the_section_filter_no_longer_discards_the_values_the_parser_finds():
    text = " ".join(SECTIONS.values())
    parsed = extract_parameters(text)
    filtered = specs_from_sections("K262080", SECTIONS)
    assert parsed, "the text contains number-with-unit values"
    assert len(filtered.parameters) >= len(parsed) - 1, (len(filtered.parameters), len(parsed))


def test_a_range_reading_still_yields_both_ends():
    """The notation R94 blamed was always readable; this pins it so the next round cannot blame it again."""
    result = specs_from_sections("K1", {"technological_characteristics": "sizes 0.1 mm to 0.6 mm"})
    values = sorted({parameter.value for parameter in result.parameters})
    assert values == ["0.1", "0.6"], values
