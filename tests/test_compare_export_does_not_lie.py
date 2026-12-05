"""A downloaded file is trusted more than a rendered page, so the same lies matter more there.

Round 290, porting the deployed line's round 77 (`b9ef0b7b`). That commit's own summary is the argument:

    1. `/download?...kind=compare` returned **500** for csv/md/json - the filename went into a latin-1 header.
    2. Then it answered **200 with a header row and no data rows**: the export resolved names itself and
       groups did not match. **Worse than the 500, because it looks like success.**
    3. Then the file wrote what the page had just been taught not to.

Measured on this branch before the port, three of those were present:

    compare_csv       `item.get("papers") or 0`           a group's None became **0**
    compare_csv       `patents_covered = "yes"`           a 980-patent sample count claimed coverage
    compare_markdown  `f"{c.get(key) or 0:,}"`            「相关论文 0」 for a group

After the port, both formats on a group row:

    CSV  美敦力（14 个法人）,,98258,268,277123,1682,178,no,,,,
    MD   | 专利 | 178（样本） | 52（样本） |
    MD   | 相关论文 | —（不比较） | —（不比较） |

The row now carries `patents_coverage: "sample"` from the router, because the export cannot tell from the
number alone whether 178 came from a census or from a sample of 980.
"""

from __future__ import annotations

import csv
import io
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.export import compare_csv, compare_markdown  # noqa: E402

GROUP = SimpleNamespace(label="美敦力", english="M", note="", key="美敦力", ir_url="")


def _row(**overrides) -> dict:
    row = {
        "found": True, "company_name": "美敦力（14 个法人）", "query": "美敦力",
        "devices": 98258, "clearances": 268, "failures": 277123, "trials": 1682,
        "patents": 178, "papers": None, "clearances_unlinked": False, "group": GROUP,
        "patents_coverage": "sample",
    }
    row.update(overrides)
    return row


def _csv_rows(*rows) -> list[list[str]]:
    return list(csv.reader(io.StringIO(compare_csv(list(rows)))))


def _cell(rows: list[list[str]], header_row: list[str], column: str) -> str:
    return rows[1][header_row.index(column)]


def test_a_group_paper_count_is_empty_in_csv_not_zero():
    rows = _csv_rows(_row())
    assert _cell(rows, rows[0], "papers") == "", "a downloaded CSV printed 0 for 'not compared'"


def test_a_sample_based_patent_count_does_not_claim_coverage():
    rows = _csv_rows(_row())
    assert _cell(rows, rows[0], "patents_covered") == "no"
    assert _cell(rows, rows[0], "patents") == "178"


def test_a_census_patent_count_still_claims_coverage():
    rows = _csv_rows(_row(patents_coverage=None, patents=12))
    assert _cell(rows, rows[0], "patents_covered") == "yes"


def test_markdown_writes_a_dash_for_a_group_paper_row():
    lines = [l for l in compare_markdown([_row()]).splitlines() if l.startswith("| 相关论文")]
    assert len(lines) == 1
    assert "—（不比较）" in lines[0]
    assert "| 0 |" not in lines[0]


def test_markdown_marks_a_sample_based_patent_count():
    lines = [l for l in compare_markdown([_row()]).splitlines() if l.startswith("| 专利")]
    assert len(lines) == 1
    assert "178（样本）" in lines[0]


def test_a_company_with_real_papers_still_prints_the_number():
    text = compare_markdown([_row(company_name="BAUERFEIND AG", papers=12, patents_coverage=None)])
    line = [l for l in text.splitlines() if l.startswith("| 相关论文")][0]
    assert "12" in line
    assert "不比较" not in line


def test_the_router_marks_group_rows_as_sample_based():
    """The export cannot tell a census from a sample by the number, so the row has to say it."""
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert '"patents_coverage": "sample"' in source
