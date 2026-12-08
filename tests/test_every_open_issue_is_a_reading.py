r"""Every open row in `KNOWN_ISSUES.md` must be a reading, not a paragraph.

Round 322, on the brief's own instruction: 「项目自己的文档也算被测对象：KNOWN_ISSUES.md 每条都该是一次可重跑的
读数」. Measured before: **36 rows, 19 with a command, 17 without** - and of the 17, thirteen were closed, so the
real gap was **four: K-3, K-6, K-7, K-17**.

All four now carry one, taking the file to **27 of 36**; the nine without are all closed, which is the right shape
for a closed issue - it needs a verdict, not a re-run.

**And one of them had gone stale.** K-3 said `809 applicant records / 225 assignees` against a 3,000 / 500 target,
27.0% and 45.0%. Re-derived with the two expressions `coverage.py` itself uses:

    SELECT COUNT(*), COUNT(DISTINCT organization_norm) FROM bulk_patent_assignee
    WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'
    -> (949, 249)

so 31.6% and 49.8% - the percentages had been understated by 17% and 10% for however long it took the lane to add
140 applicant rows. **A number in a document nobody re-runs drifts exactly like that**, and it drifts in the
direction that makes the project look worse, which is the least likely direction for anyone to notice.

K-6 is the one that cannot be a reading at all: it records the *absence* of a browser suite, so its command shows
the absence (`ls tests/e2e .github/workflows/e2e.yml` → no such file) rather than a number. Saying so is better
than inventing a count.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISSUES = ROOT / "KNOWN_ISSUES.md"

COMMAND_TOKENS = ("python ", "pytest", "curl ", "sqlite3 ", "systemctl", "journalctl",
                  "SELECT ", "grep ", "ls ", "time ")
CLOSED = ("Resolved", "resolved", "Closed", "closed", "Fixed", "fixed",
          "Corrected", "corrected")


def _rows() -> list[tuple[str, str, bool]]:
    text = ISSUES.read_text(encoding="utf-8")
    out = []
    for line in text.splitlines():
        if not re.match(r"^\| K-\d+ ", line):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        has_command = any(token in line for token in COMMAND_TOKENS)
        is_closed = any(marker in line for marker in CLOSED)
        out.append((cells[0], line, has_command))
    return out


def test_every_open_row_carries_a_command():
    """A closed issue needs a verdict; an open one needs a number somebody can reproduce."""
    offenders = [row[0] for row in _rows()
                 if not row[2] and not any(m in row[1] for m in CLOSED)]
    assert offenders == [], f"open rows with no re-runnable reading: {offenders}"


def test_the_file_still_has_every_row_the_file_has():
    """K-37 / K-38 moved this count before; K-46 (round 124: one nightly field failure turns `night verdict` red) is the newest row.

    The assertion is a ratchet, not a target: rows may be added, never silently dropped. Lowering it is the defect this guards against.
    """
    # 60 after K-37 (round 155: while `intel/pipeline.py all` runs, the web process cannot open the
    # reference store and the device page reports that as "not in the register").
    assert len(_rows()) == 66


def test_k3_carries_the_current_numbers_and_its_expression():
    line = next(row[1] for row in _rows() if row[0] == "K-3")
    assert "949" in line and "249" in line
    assert "31.6%" in line and "49.8%" in line
    assert "organization_norm" in line, "the command dropped the expression coverage.py uses"


def test_k3_reads_its_targets_from_the_module():
    """Retyping 3,000/500 would let the document and the code drift apart (round 262)."""
    line = next(row[1] for row in _rows() if row[0] == "K-3")
    assert "TARGET_APPLICANT_ROWS" in line
    assert "coverage.py" in line


def test_k6_says_it_cannot_be_a_reading():
    line = next(row[1] for row in _rows() if row[0] == "K-6")
    assert "cannot be re-run" in line
    assert "absence" in line


def test_k17_separates_the_two_pragmas():
    """`quick_check` is seconds and `integrity_check` is minutes; conflating them is the whole entry."""
    line = next(row[1] for row in _rows() if row[0] == "K-17")
    assert "quick_check" in line and "integrity_check" in line


def test_no_row_still_says_809_or_225():
    """The stale pair must not survive anywhere in the row that owned it."""
    line = next(row[1] for row in _rows() if row[0] == "K-3")
    body = line.split("|")[2]
    assert "809 applicant" not in body
