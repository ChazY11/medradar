r"""Three instruments that lie quietly, written where a session reads before its first measurement.

Round 354. All three were measured the hard way in this session, and each produced a number that looked wrong about
the code and was wrong about the measurement.

**1. PowerShell `>` writes UTF-16.** `python tool.py --stdout > out.txt` turned a 14,156-byte file into 27,466 - a
94% difference that read as a generator bug. It was the redirect. Three measurements in one session were corrupted
this way; two were caught only because the number was implausible.

**2. `pytest -q` prints no summary line in this configuration.** Measured on a six-test file:

    -q                                      no "passed" line at all
    -q --no-header                          no "passed" line at all
    -q --no-header -p no:cacheprovider      no "passed" line at all
    (no -q)                                 6 passed in 0.07s

So `pytest -q | tail -1` shows dots and no count, and a round that quotes 「全量 exit 0」 has no number behind it
unless it was counted another way.

**3. `Path.read_text()` normalises newlines; `read_bytes()` does not.** `tools/README.md` is 14,298 bytes with 142
CRLF on the working copy and 14,156 bytes with none in the git blob; `--check` passes on both because it compares
text. Optimising that to bytes would make CI red on every run.

**The common shape is the audit's own subject**: a number about the wrong subject. The doc sentence that makes this
worth a section is 「before quoting a measurement, ask what the instrument produced rather than what the code
produced」.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGENTS = ROOT / "AGENTS.md"


def _text() -> str:
    return AGENTS.read_text(encoding="utf-8")


def test_the_section_exists_and_sits_before_the_hard_rules():
    text = _text()
    assert "## Measuring" in text
    assert text.index("## Measuring") < text.index("## Hard rules")


def test_all_three_instruments_are_named_with_their_measurement():
    text = _text()
    assert "UTF-16" in text and "27,466" in text
    assert "no \"passed\" line at all" in text
    assert "14,298" in text and "14,156" in text


def test_the_pytest_table_is_the_one_that_was_measured():
    """Four rows, three of them silent - a claim that can be re-run."""
    text = _text()
    assert "-q --no-header -p no:cacheprovider      no" in text
    assert "6 passed in 0.07s" in text


def test_the_counter_advice_is_present():
    """「全量 exit 0」 with no count is exactly the shape this section is about."""
    assert "--collect-only -q" in _text()


def test_it_points_at_the_entry_that_lists_eleven_more():
    assert "一个数在对错的题目上" in _text()


def test_the_common_shape_is_stated():
    assert "a number about the wrong subject" in _text()
