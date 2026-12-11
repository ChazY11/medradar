#!/usr/bin/env python3
"""Some documents extract as shifted letters - can the shift be measured and undone?

R100 measured that **60 of the 74** sectionless documents carry garbled text: a control-character share above 2%, and
high-frequency tokens that are Caesar-shifted English (`vxemhfwv` = `subject` +3, `zlwk` = `with`). That is a custom font
without a ToUnicode map, and the extraction is faithful to the wrong mapping.

Two questions, both answerable with numbers:

1. **Is it really a constant shift?** Try all 25 shifts in both directions, score each by how many resulting tokens are real
   English words from a small embedded list, and report the best score. A wrong hypothesis scores near zero.
2. **Does undoing it produce readable sections?** Run `find_sections` on the decoded text and compare.

`WORDLIST` is deliberately small and specific (function words + device vocabulary). A large dictionary would let any shift
score well on a long document; the point is a sharp peak at the true shift.
"""
from __future__ import annotations

import unicodedata
from collections import Counter

#: Function words + device-spec vocabulary. Both lists matter: function words dominate any English text, and the device
#: words are what the section finder needs to see.
WORDLIST = frozenset("""
the of and to in for with is are was were be been being that this these those from by on at as or an it its
device devices system systems catheter sheath balloon stent delivery guide wire needle syringe implant
patient patients use used using intended indication indications contraindication warning precaution
description principles operation performance testing test tests results clinical studies data summary
sterilization sterile material materials biocompatibility size sizes diameter length French mm cm inch
dose volume pressure flow rate temperature time seconds minutes hours accuracy precision
""".split())

LETTERS = "abcdefghijklmnopqrstuvwxyz"
SHIFTS = [shift for shift in range(1, 26) if shift != 13 or True]


def control_ratio(text: str) -> float:
    """Share of characters in Unicode control/private-use categories."""
    if not text:
        return 0.0
    control = sum(1 for char in text if unicodedata.category(char) in ("Cc", "Co", "Cn"))
    return control / len(text)


def shift_text(text: str, shift: int) -> str:
    """Move letters by `shift` positions (negative = towards `a`), leave everything else alone."""
    out = []
    for char in text:
        lower = char.lower()
        if lower in LETTERS:
            moved = LETTERS[(LETTERS.index(lower) + shift) % 26]
            out.append(moved.upper() if char.isupper() else moved)
        else:
            out.append(char)
    return "".join(out)


def score(text: str) -> int:
    """How many tokens are real words. One number, comparable across shifts."""
    hits = 0
    for token in text.split():
        cleaned = token.strip(".,;:()[]{}\"'/\\|<>*_`~!?—–-").lower()
        if cleaned in WORDLIST:
            hits += 1
    return hits


def best_shift(text: str) -> tuple[int, int, int]:
    """`(shift, score, baseline)` - the shift whose decoded text scores highest, against shift 0."""
    sample = text[:20000]
    baseline = score(sample)
    best = (0, baseline)
    for shift in range(-25, 26):
        if shift == 0:
            continue
        candidate = score(shift_text(sample, shift))
        if candidate > best[1]:
            best = (shift, candidate)
    return best[0], best[1], baseline


def looks_garbled(text: str, *, control_threshold: float = 0.02, word_floor: int = 20) -> bool:
    """Garbled when control characters are common **or** almost no token is a real word."""
    if not text or len(text) < 200:
        return False
    if control_ratio(text) > control_threshold:
        return True
    return score(text[:20000]) < word_floor


def decode(text: str) -> tuple[str, dict]:
    """Undo the best-scoring shift. Returns the text and the evidence for the decision."""
    shift, best, baseline = best_shift(text)
    # 「改进了」的判据要同时看两件事：**解出来的真实词够多**（绝对值）**且**远多于原来的（相对值）。
    # 只看相对值，一段本来就有 3 个词的短文本会因为 3 → 9 被判成「值得解」；只看绝对值，
    # 一段本来就正常的文本会被无谓位移。第一版把绝对值定在 20，短样本实测只有 13 个词就被否掉了。
    evidence = {"shift": shift, "score": best, "baseline": baseline,
                "control_ratio": round(control_ratio(text), 4),
                "improved": best >= 8 and best >= max(3, baseline * 3)}
    return (shift_text(text, shift) if evidence["improved"] else text), evidence


def main() -> int:  # pragma: no cover - manual probe helper
    import sys
    text = sys.stdin.read()
    decoded, evidence = decode(text)
    print(evidence)
    print(decoded[:400])
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
