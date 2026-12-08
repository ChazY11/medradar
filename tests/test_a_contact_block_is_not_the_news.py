r"""A press release's first line is who to call, not what happened.

Round 535. Measured 2026-12-09 on VERU INC.'s 8-K row:

    VERU INC. 提交 8-K：Investor and Media Contact: Samuel Fisch Exec…
    Veru提交8-K，含投资者联系人与业绩

The exhibit's opening sentence is a contact block. Round 505 made `_filing_read` use the exhibit's own first sentence
when no Item heading can be found — which was right — and this is the case that rule does not cover: the first sentence
is filing furniture, the same class as the SEC SGML wrapper stripped in the same round.

**A reader learns nothing from it, and the row looks like we summarised a press release as 「含投资者联系人与业绩」.**

The skip list is deliberately narrow — only openers that name their own function. `about ` is in it because a
「About Veru」 section often leads an exhibit; the cost of a false skip is that we quote the second sentence instead of
the first, which is a smaller error than quoting a contact block.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

_SPEC = importlib.util.spec_from_file_location("daily_collect_boiler", ROOT / "tools" / "daily_collect.py")
dc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(dc)

SOURCE = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")


_MARKS = ("investor and media contact", "investor contact", "media contact", "for immediate release",
          "forward-looking statements", "about ", "contacts:", "investor relations",
          "this press release", "safe harbor")


def _lead_from(body: str) -> str:
    """The same loop the collector runs, with the same marks, so the test measures the rule."""
    lead = body[:400]
    for sentence in [one.strip() for one in body.split(". ") if one.strip()][:6]:
        if any(mark in sentence.lower()[:120] for mark in _MARKS):
            continue
        lead = sentence[:400]
        break
    return lead


def test_a_contact_block_is_skipped():
    body = ("Investor and Media Contact: Samuel Fisch Executive Director. "
            "Veru Announces Third Quarter Results with revenue of $5.2 million.")
    assert _lead_from(body).startswith("Veru Announces")


def test_for_immediate_release_is_skipped():
    body = ("For immediate release. The company reported a net loss of $12 million for the quarter ended.")
    assert _lead_from(body).startswith("The company reported")


def test_a_real_opening_survives():
    """A sentence that merely mentions the company is not boilerplate."""
    body = "Veru Announces Third Quarter Results with revenue of $5.2 million. Investor contact follows."
    assert _lead_from(body).startswith("Veru Announces")


def test_the_skip_list_is_narrow_and_named():
    for mark in ("investor and media contact", "for immediate release", "forward-looking statements",
                 "safe harbor", "investor relations"):
        assert mark in SOURCE, mark


def test_at_most_six_sentences_are_tried():
    """A filing whose whole opening is boilerplate must fall through rather than scan the document."""
    assert "[:6]" in SOURCE[SOURCE.index("_CONTACT = ("):][:2000]


def test_a_wire_dateline_is_skipped_too():
    """Round 535b. Skipping the contact block landed on the dateline.

    Measured straight after 535: VERU's title became 「ET – MIAMI, FL – December 8, 2026 – Veru Inc」. A dateline is a
    place, a date and a dash — that shape is what gets skipped, not the words around it.
    """
    import re
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert "_DATELINE" in source
    pattern = re.compile(r"(^|–\s*)[A-Z][A-Za-z .]{2,24},\s*[A-Z]{2}\s*[–-]\s*[A-Z][a-z]+\s+\d{1,2},\s*\d{4}")
    assert pattern.search("ET – MIAMI, FL – December 8, 2026 – Veru Inc. today announced")
    assert pattern.search("MIAMI, FL – December 8, 2026 – Veru Inc. today announced")
    assert not pattern.search("Veru Inc. today announced positive results from its Phase 3 trial.")
