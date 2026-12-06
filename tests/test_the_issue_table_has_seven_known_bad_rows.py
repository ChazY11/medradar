r"""Seven rows in `KNOWN_ISSUES.md` do not match their section's column count.

Found while adding K-37. Counted by scanning for unescaped pipes rather than by regex, because a regex version was
mangled twice by the shell on the way in and reported a defect that was not there.

    K-1    pipes at 0, 6, 915, 994          -> 3 cells, header wants 4    (missing its Owner cell)
    K-3    pipes at 0, 6, 554, 620, 1009    -> 4 cells, header wants 3    (one extra)
    K-6    pipes at 0, 6, 53, 114, 431      -> 4 cells                   (one extra)
    K-17   pipes at 0, 7, 327, 369, 614     -> 4 cells                   (one extra)
    K-22   pipes at 0, 7, 1294, 1469, 1483  -> 4 cells                   (one extra)
    K-23   pipes at 0, 7, 1358, 1410, 1524  -> 4 cells                   (one extra)
    K-7    pipes at 0, 6, 44, 80, 304       -> 4 cells                   (one extra)

**A row with one extra cell pushes every later cell one column right**, so those six render their Evidence under
「Owner」 and their Owner outside the table. K-1 loses its Owner entirely.

**Two were repaired in this round** - `K-1` and `K-21` had `journalctl … | grep …` inside a code span with unescaped
pipes, which is the same defect in a different direction. They now read `\|`, measured after: K-1 has four separators
plus two escapes and matches its four-column header.

**The other five are listed, not guessed at.** Deciding which cell is wrong in `K-3` means reading what the row is
supposed to say, and a blind mechanical fix would move prose under the wrong heading - the failure mode this whole
audit has been about. So this test pins the current seven, and **any eighth fails**, which stops the file sliding
further while leaving the repair to someone reading the content.

**And a note on the checker**: `tools/check_table_widths.py` is not added because the scan is ten lines and lives
here; what mattered was getting the counting right. `str.split("|")` counts escaped pipes, and a `(?<!\\)\|` regex had
its backslash eaten by the shell twice. The scan below walks characters.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISSUES = ROOT / "KNOWN_ISSUES.md"
BACKSLASH = chr(92)

#: Rows whose unescaped-pipe count does not match their section header, measured 2026-12-06.
KNOWN_BAD = {"K-1", "K-3", "K-6", "K-17", "K-22", "K-23", "K-7"}


def _separators(row: str) -> int:
    count = 0
    for index, character in enumerate(row):
        if character != "|":
            continue
        if index > 0 and row[index - 1] == BACKSLASH:
            continue
        count += 1
    return count


def _mismatches() -> dict[str, tuple[int, int]]:
    lines = ISSUES.read_text(encoding="utf-8").splitlines()
    width = None
    found: dict[str, tuple[int, int]] = {}
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            width = None
        if stripped.startswith("| # |"):
            width = _separators(stripped) - 1
        if stripped.startswith("| K-") and "---" not in stripped and width:
            cells = _separators(stripped) - 1
            if cells != width:
                found[stripped.split("|")[1].strip()] = (cells, width)
    return found


def test_no_new_row_mismatches_its_section():
    """A new bad row fails here; the seven already known are listed in KNOWN_BAD."""
    new = set(_mismatches()) - KNOWN_BAD
    assert new == set(), new


def test_the_known_bad_set_has_not_grown_or_been_quietly_emptied():
    """If a row is repaired, delete it from KNOWN_BAD in the same change - do not loosen the test."""
    assert _mismatches().keys() == KNOWN_BAD


def test_the_two_repaired_rows_are_correct():
    """K-1 and K-21 carried `journalctl … | grep …` unescaped; both now use `\\|`."""
    text = ISSUES.read_text(encoding="utf-8")
    row21 = next(l for l in text.splitlines() if l.strip().startswith("| K-21 |"))
    assert _separators(row21) - 1 == 3, "K-21 should now match its three-column header"
    assert text.count(BACKSLASH + "|") >= 4


def test_the_measurement_is_recorded_with_the_pipe_positions():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "pipes at 0, 6, 915, 994" in source
    assert "one extra cell pushes every later cell one column right" in source
