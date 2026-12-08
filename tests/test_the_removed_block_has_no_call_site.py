r"""A block removed from one call site is not removed, and an empty block looks the same as a deleted one.

Round 518, founder instruction of round 508: 「首页行业之声换成别的吧，说实话这方面真的没有什么信息」.

Round 508 removed `_voices_block` from `_coverage_note` and from the nav. There was a **second, separate call site** in
`page()` that nobody looked for. Measured 2026-12-09 at 03:44, that looked fine:

    live /daily/2026-12-09     「行业里的声音」 0 times
    _voices_block('2026-12-09')  →  0 characters

**One reason only**: the 05:10 voices timer had not run, so `data/radar/voices/2026-12-09.json` did not exist and the
function returned "". At 05:10 every morning the file appears and the block the founder removed would come back on the
reader's page, with no code change to blame and no test to fail.

**The lesson is narrower than "grep twice".** An empty return and a deleted call are indistinguishable from the outside,
and the page looked exactly as intended while the call was still there. The guard has to be on the call graph, not on
the rendered text.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAILY = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")


def _call_sites(source: str) -> list[str]:
    """Every `_voices_block(...)` that is a call, not the definition and not a mention in a comment."""
    found = []
    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith('"""'):
            continue
        if "_voices_block(" in stripped and "def _voices_block" not in stripped:
            found.append(stripped)
    return found


def test_nothing_on_the_reader_path_calls_it():
    """Measured: the second call site survived round 508 and produced 0 characters only because the file was absent."""
    assert _call_sites(DAILY) == [], _call_sites(DAILY)


def test_the_function_is_kept_because_it_documents_the_lane():
    """`/voices` still answers and the collector still runs; the function is the record of what the lane was."""
    assert "def _voices_block(" in DAILY


def test_the_coverage_note_does_not_mention_it_either():
    note = DAILY[DAILY.index("def _coverage_note("):]
    note = note[:note.index("\ndef ")]
    assert "_voices_block(" not in note


def test_the_reason_is_recorded_where_the_call_was():
    """A future session must be able to see why it was removed without reading an issue tracker."""
    assert "Round 518" in DAILY
    assert "05:10" in DAILY


def test_the_intel_block_is_also_unreferenced():
    """Round 519, the second half of the founder's instruction: 「深度报告也换一下」.

    Checked with the lesson of round 518 in hand — a removed block that still has a caller looks deleted for exactly as
    long as its data is absent. Measured 2026-12-09: grep _landing_intel across medradar/radar/*.py returns the
    definition and nothing else, unlike _voices_block, which had a live caller in page().
    """
    pages_source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    calls = [line.strip() for line in pages_source.splitlines()
             if "_landing_intel(" in line and "def _landing_intel" not in line
             and not line.strip().startswith("#")]
    assert calls == [], calls


def test_the_route_it_pointed_at_still_answers():
    """The founder removed its place on the front page, not the report."""
    pages_source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert 'link("/intel", "深度报道", "intel")' in pages_source


def test_the_docstring_warns_a_future_session():
    pages_source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    body = pages_source[pages_source.index("def _landing_intel("):]
    body = body[:body.index(chr(34) * 3, body.index(chr(34) * 3) + 3)]
    assert "NOT ON ANY READER PATH" in body
    assert "Do not re-wire this" in body
