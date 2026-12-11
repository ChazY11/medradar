"""R96: 26 of the 131 `NO_VALUES` documents do contain numbers - and refusing them is correct.

Measured on production 2026-12-12 over the whole population (not a sample):

```
NO_VALUES 的构成 · 131 份
  语料真的没有数字+单位：105
  解析器看见、过滤器丢掉了：26（按整篇文本算可救回 726 条数值）
```

The 26 looked like a filter bug. Their section names say otherwise:

```
K260776: device_description · indications_for_use · predicate_device · predicate_device
K262136: device_description · indications_for_use · substantial_equivalence
K262386: indications_for_use · predicate_device · predicate_device
```

The numbers live in `predicate_device` / `substantial_equivalence` - the **comparison device's** description. Keeping them
out is the founder's rule, not a defect, and a test asserts it.

One genuine alias gap: `indications` was on the whitelist while 510(k) summaries write `indications_for_use`. Re-running the
10 flagged documents with that alias recovers values in **1** (K260431, 3 values) and leaves the other 9 at 0 - which is how
the two causes were separated rather than guessed.
"""
from __future__ import annotations

from medradar.radar.specs import SPEC_SECTIONS, extract_parameters, specs_from_sections

PREDICATE_ONLY = {"indications_for_use": "Sterile sheath, 6 Fr, 90 cm.",
                  "predicate_device": "The predicate catheter is 7 Fr and 110 cm long."}
OWN_ONLY = {"indications_for_use": "For access to vessels 2 mm to 10 mm in diameter."}


def test_the_indications_alias_is_on_the_whitelist():
    assert "indications" in SPEC_SECTIONS
    assert "indications_for_use" in SPEC_SECTIONS


def test_a_predicate_device_number_is_never_attributed_to_our_device():
    """`predicate_device` describes the comparison product; counting it would substitute another device's spec."""
    assert "predicate_device" not in SPEC_SECTIONS
    assert "substantial_equivalence" not in SPEC_SECTIONS
    kept = specs_from_sections("K1", PREDICATE_ONLY).parameters
    values = {p.value for p in kept}
    # 我们自己的器械是 6 Fr / 90 cm；7 Fr / 110 cm 是 predicate 的，**一个都不能进来**。
    assert values == {"6", "90"}, values
    assert "7" not in values and "110" not in values


def test_our_own_indications_do_yield_values_through_the_alias():
    result = specs_from_sections("K260431", OWN_ONLY)
    values = {parameter.value for parameter in result.parameters}
    assert values == {"2", "10"}, values


def test_the_parser_sees_more_than_the_filter_keeps_on_a_predicate_document():
    """The 726-value gap is real; the test pins that it is the *filter* refusing, not the parser failing."""
    text = " ".join(PREDICATE_ONLY.values())
    parsed = len(extract_parameters(text))
    kept = len(specs_from_sections("K1", PREDICATE_ONLY).parameters)
    assert parsed == 4, parsed
    assert kept == 2, kept
    assert parsed > kept, "the two predicate values must be refused, not attributed"
