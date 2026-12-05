"""Every number in a generated sentence must come from the facts it was given.

Why this file exists
--------------------
The objective asks for an analyst voice produced by *constrained generation*: the numbers must all
hit the fact set, or the sentence falls back to a template. That constraint has to be a check rather
than an intention, because a sentence that says 42% when the fact is 41.8% reads exactly like a
sentence that says 41.8% - the reader has no way to tell, and CONSTITUTION 1 forbids a fabricated
number in any context.

The guard is written before any model is involved on purpose: the same function then sits in front
of a language model's output, and "how often did the generator invent a figure" becomes a number
somebody can watch.

What is pinned here:
  * a sentence that only uses its facts passes, and a big integer is grouped as this site groups;
  * a sentence that carries any other number is refused, and the refusal names the number - not
    because naming it helps the reader, but because it is the only way to see what went wrong;
  * with a fallback the sentence degrades instead of raising, because a page must still render;
  * a missing slot is a programming error and raises, because `facts` is the vocabulary the caller
    promised - rendering "None" into a page would be the worse failure.
"""

from __future__ import annotations

import pytest

from medradar.radar.voice import (
    VoiceError,
    allowed_numbers,
    audit,
    difference,
    numbers_in,
    ratio,
    say,
    share,
    stray_numbers,
)

FACTS = {"devices": 5286601, "topics": 21, "pct": 41.8, "trials": 7356}


def test_a_sentence_using_only_its_facts_passes():
    text, ok = say("这个库有 {devices} 台设备、{topics} 个技术领域。", FACTS)
    assert ok is True
    assert text == "这个库有 5,286,601 台设备、21 个技术领域。"


def test_a_big_integer_is_grouped_and_the_guard_still_accepts_it():
    """The grouped form must be in the allowed set, or formatting would trip our own check."""
    assert "5,286,601" in allowed_numbers(FACTS)
    assert stray_numbers("共 5,286,601 台", FACTS) == []


def test_a_small_integer_is_not_grouped():
    text, _ = say("{topics} 个", FACTS)
    assert text == "21 个"


def test_an_invented_number_is_refused_and_named():
    with pytest.raises(VoiceError) as caught:
        say("{devices} 台设备，比去年多 42%。", FACTS)
    assert "42" in str(caught.value)


def test_a_rounded_fact_is_also_an_invented_number():
    """41.8 rounded to 42 is exactly the failure this guard exists for."""
    with pytest.raises(VoiceError):
        say("{pct}% 说成 42%", FACTS)


def test_a_fallback_degrades_instead_of_raising():
    text, ok = say("{devices} 台，增长 42%", FACTS, fallback="（模板）若干台。")
    assert ok is False
    assert text == "（模板）若干台。"


def test_a_missing_slot_raises_rather_than_rendering_none():
    with pytest.raises(VoiceError) as caught:
        say("有 {nope} 个", FACTS)
    assert "nope" in str(caught.value)


def test_a_none_value_renders_empty_not_null():
    text, ok = say("设备 {devices}{maybe}", {"devices": 5286601, "maybe": None})
    assert ok is True
    assert "None" not in text


def test_numbers_in_finds_them_in_order():
    assert numbers_in("5,286,601 台，21 个，41.8%") == ["5,286,601", "21", "41.8"]


def test_a_percentage_string_as_a_fact_is_allowed_in_its_own_form():
    text, ok = say("占 {share}", {"share": "41.8%"})
    assert ok is True
    assert text == "占 41.8%"


def test_audit_counts_what_had_to_be_rejected():
    report = audit([
        ("这个库有 5,286,601 台设备", FACTS),
        ("增长 42%", FACTS),
        ("21 个领域", FACTS),
    ])
    assert report["checked"] == 3
    assert report["rejected"] == 1
    assert report["examples"][0]["stray"] == ["42"]

# --------------------------------------------------------------- derived figures

TWO = {"medtronic": 12971, "zimmer": 160}


def test_a_derived_multiple_is_allowed_when_the_caller_computed_it():
    """An analyst sentence about two counts almost always carries a third figure.

    "is 81 times Zimmer's 160" has no row containing 81, and 12971/160 = 81.1 - so a guard that
    refuses it forbids the sentence the voice exists to write. The figure enters `facts` because the
    division ran, not because a generator said so.
    """
    facts = dict(TWO)
    facts["times"] = ratio(facts["medtronic"], facts["zimmer"])
    assert facts["times"] == 81
    text, ok = say("{medtronic} 条，是 Zimmer {zimmer} 条的 {times} 倍", facts)
    assert ok is True
    assert "81 倍" in text


def test_a_generator_that_invents_a_different_multiple_is_still_refused():
    """The point of deriving: 99 said against a fact of 81 is the failure, and it stays caught."""
    facts = dict(TWO)
    facts["times"] = ratio(facts["medtronic"], facts["zimmer"])
    assert stray_numbers("是 Zimmer 160 条的 99 倍", facts) == ["99"]
    with pytest.raises(VoiceError):
        say("是 Zimmer {zimmer} 条的 99 倍", facts)


def test_a_share_of_a_whole_is_a_figure_the_caller_computes():
    facts = dict(TWO)
    facts["pct"] = share(facts["zimmer"], facts["medtronic"])
    assert facts["pct"] == 1.2
    text, ok = say("Zimmer 只占 {pct}%", facts)
    assert ok is True


@pytest.mark.parametrize("call", [
    lambda: ratio(5, 0),
    lambda: ratio(None, 2),
    lambda: ratio(1, "not a number"),
    lambda: share(1, 0),
    lambda: share(None, 10),
    lambda: difference(None, 3),
])
def test_unusable_inputs_give_none_rather_than_a_made_up_number(call):
    """A ratio against nothing is not "one time as much"; it is a sentence to leave unwritten."""
    assert call() is None
