"""Say a sentence from the numbers it is allowed to use, and refuse any other number.

Why this exists
---------------
The objective asks for an analyst voice produced by *constrained generation*: every number in the
output must be one of the facts, or the sentence falls back to a plain template. That constraint is
worth having before any model is involved, for three reasons:

* a generated sentence that says 42% when the fact is 41.8% is not a style problem. It is a number
  the reader cannot check against the page it sits on, and `CONSTITUTION.md` 1 forbids fabricating a
  number in any context;
* the check is the same whether a template or a language model produced the text, so it can be
  written and tested now and simply stayed in front of a model later;
* it makes the failure visible. A sentence that had to fall back is a sentence the generator got
  wrong, and that count is the measurement of whether the voice is working.

What "the numbers it is allowed to use" means
----------------------------------------------
`facts` is the whole vocabulary: a mapping of names to values. A value may be an int, a float, a
percentage string, or already formatted ("5,286,601"). The guard collects every numeric token those
values can produce - the value itself, its grouped form, its percentage form - and then requires that
every numeric token in the output belong to that set.

Numbers the sentence needs but the facts do not contain are refused, not rounded. That is deliberate:
rounding is where "approximately" enters a page that claims to be a record.
"""

from __future__ import annotations

import re
from typing import Any, Mapping

#: A numeric token: digits with optional grouping and decimals, optionally followed by a unit we
#: treat as part of the number when comparing (%, 万, 亿, 倍, 次, 条, 个).
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
#: A `{slot}` in a template.
_SLOT = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


class VoiceError(ValueError):
    """Raised when a sentence cannot be produced from the facts it was given."""


def _variants(value: Any) -> set[str]:
    """Every numeric token this value is allowed to appear as."""
    if value is None or isinstance(value, bool):
        return set()
    if isinstance(value, str):
        # A pre-formatted string contributes its own digits, grouped or not.
        return {match.group(0) for match in _NUMBER.finditer(value)}
    try:
        number = float(value)
    except (TypeError, ValueError):
        return set()
    out = set()
    if number == int(number):
        integer = int(number)
        out.add(str(integer))
        out.add("{:,}".format(integer))
    for places in (1, 2):
        text = ("%%.%df" % places) % number
        out.add(text)
        if "." in text:
            whole, frac = text.split(".")
            out.add("{:,}".format(int(whole)) + "." + frac)
    return out


def allowed_numbers(facts: Mapping[str, Any]) -> set[str]:
    """Every numeric token the facts permit."""
    allowed: set[str] = set()
    for value in facts.values():
        allowed |= _variants(value)
    return allowed


def numbers_in(text: str) -> list[str]:
    """Every numeric token in a sentence, in order."""
    return [match.group(0) for match in _NUMBER.finditer(text or "")]


def ratio(numerator: Any, denominator: Any, *, places: int = 0) -> float | None:
    """A multiple, when both sides are real numbers and the denominator is not zero.

    Why this exists: `stray_numbers` refuses any figure the facts do not contain, and an analyst
    sentence about two counts almost always contains a third figure -

        Medtronic 有 12,971 条 PMA 记录，是 Zimmer 160 条的 81 倍

    where 81 is neither fact and is nonetheless **correct** (12971 / 160 = 81.1). A guard that
    rejects it is not safe, it is useless: it forbids the sentence the voice exists to write.

    The answer is not to loosen the guard but to move the arithmetic to the caller, where it can be
    checked. A derived figure computed here is right because the division ran, not because a
    generator said so - so it enters `facts` and the guard keeps refusing everything else.

    Returns None rather than 0 or 1 when the inputs are unusable, because a ratio against nothing is
    not "one time as much", it is a sentence that should not be written.
    """
    try:
        top, bottom = float(numerator), float(denominator)
    except (TypeError, ValueError):
        return None
    if bottom == 0:
        return None
    return round(top / bottom, places) if places else round(top / bottom)


def share(part: Any, whole: Any, *, places: int = 1) -> float | None:
    """A percentage of a whole, or None when the whole is nothing.

    Same reasoning as `ratio`: "占 41.8%" is a figure no row contains, and refusing it would leave
    the voice able to recite counts and nothing else. It is computed, so it is checkable.
    """
    try:
        piece, total = float(part), float(whole)
    except (TypeError, ValueError):
        return None
    if total == 0:
        return None
    return round(100.0 * piece / total, places)



def stray_numbers(text: str, facts: Mapping[str, Any]) -> list[str]:
    """The numeric tokens in `text` that the facts cannot account for."""
    allowed = allowed_numbers(facts)
    return [token for token in numbers_in(text) if token not in allowed]


def say(template: str, facts: Mapping[str, Any], *, fallback: str | None = None) -> tuple[str, bool]:
    """Fill `template` from `facts`, returning the sentence and whether it passed the guard.

    The template uses `{name}` slots and nothing else - no expressions, no formatting specs. Each
    slot is replaced by the value's plain form. If the result contains a number the facts cannot
    account for (possible when a value is itself formatted strangely, or when the template carries a
    literal like "第 3 条"), the sentence is rejected and `fallback` is used instead.

    A missing slot name is a programming error, not a data condition: `facts` is the vocabulary the
    caller promised, so a template that names something else raises rather than rendering "None"
    into a page.

    **A rejection is not counted here.** The second element of the return value says whether this
    sentence passed, and it is up to the caller to notice - `_landing_verdict` keeps the flag out of
    the page and nothing else looks at it. There is no process-wide counter, deliberately: today
    every consumer is a template whose figures come from `n(some_count)`, so the counter would read
    zero forever and look like a working check. When a generator exists, the number worth watching is
    "how many sentences did it have to be replaced", and the place to keep it is where the generator
    runs - not a module-level global that tests have to reset.
    """
    missing = [name for name in _SLOT.findall(template) if name not in facts]
    if missing:
        raise VoiceError("template names facts that were not supplied: %s" % ", ".join(sorted(set(missing))))

    def replace(match: re.Match[str]) -> str:
        value = facts[match.group(1)]
        if value is None:
            return ""
        # Large integers read as 5,286,601 on this site, and the grouped form is already in the
        # allowed set (`_variants` emits both), so formatting here cannot trip the guard below.
        if isinstance(value, int) and not isinstance(value, bool) and abs(value) >= 10_000:
            return "{:,}".format(value)
        return str(value)

    sentence = _SLOT.sub(replace, template).strip()
    stray = stray_numbers(sentence, facts)
    if stray:
        if fallback is None:
            raise VoiceError("the sentence uses numbers the facts do not contain: %s"
                             % ", ".join(stray))
        return fallback, False
    return sentence, True


def audit(sentences: list[tuple[str, Mapping[str, Any]]]) -> dict[str, Any]:
    """Check a batch of (sentence, facts) pairs and report what had to be rejected.

    This is the number that says whether a voice is working: `rejected` is how often a sentence
    carried a figure the record cannot support.

    It is **offline and has no production caller**, which is a state rather than an oversight. The
    site's own prose is templates - each figure comes from `n(some_count)` in the code that renders
    the page - so pointing this at those sentences reports zero and proves nothing: a check on
    generated text cannot audit text that was not generated. Round 47 learned that by trying it.

    Its use is a batch: the sentences a generator proposed for one run, checked together, with the
    rejected ones kept as examples. That is why it takes a list rather than being a counter - the
    examples are the part that tells you what the generator is doing wrong.
    """
    rejected: list[dict[str, Any]] = []
    for sentence, facts in sentences:
        stray = stray_numbers(sentence, facts)
        if stray:
            rejected.append({"sentence": sentence, "stray": stray})
    return {"checked": len(sentences), "rejected": len(rejected),
            "examples": rejected[:5]}


__all__ = ["VoiceError", "allowed_numbers", "audit", "numbers_in", "ratio", "say", "share",
           "stray_numbers"]
