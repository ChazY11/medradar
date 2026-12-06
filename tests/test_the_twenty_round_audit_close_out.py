r"""Twenty rounds close out here - and the close-out must not claim more than was measured.

The audit file states what each round found, the readings for both of the user's requirements, and - the part that
matters most - **what was not done and where it is stuck.**

Four numbers in it are re-checkable commands rather than remembered figures:

    python -m pytest tests --collect-only -q        3,069 tests / 209 files
    python -m pytest tests -q                       exit 0
    python tools/governance/check_licence.py        PASS (20 checks)
    python tools/fda_id_check.py                    53/53 resolved through openFDA

**And four entries are about this session's own mistakes**, because a close-out that reports only the defects it found
in the code is the same half-truth the nineteen rounds catalogued: round 4's contaminated timing (156 s against a
clean 11.02 / 0.62), round 8's four reverted edits, round 13's unique-but-wrong-location anchor, and round 16's
first link check that measured its own defaults instead of the links.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "radar" / "AUDIT_20_ROUNDS.md"


def _text() -> str:
    return DOC.read_text(encoding="utf-8")


def test_all_twenty_rounds_are_rowed():
    text = _text()
    for round_number in range(1, 21):
        assert f"| {round_number} |" in text, round_number


def test_both_requirements_have_a_reading():
    text = _text()
    assert "要求一：网页跳转" in text
    assert "要求二：前十大" in text


def test_the_link_table_separates_verified_from_cannot_say():
    """34/34 NCT verified, 8/10 IR verified, 55 and 15 unverifiable - and which is which."""
    text = _text()
    assert "34/34 = 200" in text
    assert "8/10 = 200" in text
    assert "53/53" in text


def test_the_undone_list_names_a_blocker_for_each_item():
    text = _text()
    assert "没做完的，以及卡在哪" in text
    assert "Akamai 挑战 + K-34" in text
    assert "3.74 GB" in text


def test_the_four_personal_mistakes_are_in_the_close_out():
    text = _text()
    assert "156 秒" in text
    assert "失败四次" in text
    assert "唯一不等于位置对" in text
    assert "16 条非 200" in text


def test_the_branch_state_is_stated_with_numbers():
    text = _text()
    assert "201 个 commit" in text
    assert "0 未提交" in text
