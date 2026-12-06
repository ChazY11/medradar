r"""Audit 14/20 - three edits failed the same way, so the fix is a tool rather than more care.

Rounds 8, 9 and 13 each lost a repair attempt to an anchor. The file's shape explains why:

    medradar/radar/pages.py   12,090 lines
      body = f (three quotes)     12 occurrences
      return {                    26 occurrences
      def                        265 functions
      <p class="small muted">    193 occurrences

**Any anchor shorter than a few lines is likely to be ambiguous**, and it fails silently in two different ways -
which is why care alone did not fix it:

  * two matches  -> the edit hits the first, which may be another function
  * one match    -> **uniqueness is not location**

`tools/anchor_check.py` prints every match with its line number **and its enclosing function**, and exits 0 / 1 / 2
for unique / ambiguous / absent.

**Replayed on the three real failures**, before any edit:

    'def summary(store, group: Group) -> dict[str, Any]:'
      -> 1 match, line 778, in def summary                          exit 0
    '"sample": sample}'
      -> 1 match, line 578, **in def _patents** (not summary at 778) exit 0
    'body = f (three quotes)'
      -> **12 matches**, landing(352) · ops_page(1977) · card(3319) · _watermark_cell(4714) · map_page(4860) ·
         topic_page(4957) · _card(6189) · _missing_line(8386) · paper_page(8701) · lit_cell(9426) ·
         area_page(9795) · stamp(10041)                                     exit 1

**The second one is the round-9 failure and the third is the round-13 failure, both visible before editing.** The
second is why the tool prints the enclosing function: it had exactly one match, so a uniqueness check alone would have
passed it and the edit would still have landed in `_patents`.

**And writing the tool reproduced the same bug it exists to prevent**: its own docstring contained a literal triple
quote and closed the string, twice in this file and once in round 13's test file. Both surfaced only at import. That
is recorded in the tool's docstring so the next author does not pay for it again.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "anchor_check.py"
PAGES = ROOT / "medradar" / "radar" / "pages.py"
GROUPS = ROOT / "medradar" / "radar" / "groups.py"


def _run(path: Path, anchor: str) -> tuple[int, str]:
    result = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), str(path), anchor],
                            capture_output=True, text=True, cwd=str(ROOT))
    return result.returncode, (result.stdout or "") + (result.stderr or "")


def test_an_ambiguous_anchor_exits_one_and_lists_every_function():
    code, out = _run(PAGES, 'body = f"""')
    assert code == 1, out
    assert "12 match" in out
    for name in ("landing", "map_page", "paper_page"):
        assert name in out, name


def test_a_unique_anchor_prints_its_enclosing_function():
    """Uniqueness is not location - this is the check that would have caught round 9."""
    code, out = _run(GROUPS, '"sample": sample}')
    assert code == 0, out
    assert "def _patents" in out
    assert "def summary" not in out


def test_an_absent_anchor_exits_two():
    code, out = _run(PAGES, "this string does not occur in the file")
    assert code == 2, out
    assert "not found" in out


def test_the_anchor_is_matched_literally():
    """A regex would be a different question from the one `edit` asks."""
    code, _ = _run(GROUPS, "def summary(store, group: Group) -> dict[str, Any]:")
    assert code == 0


def test_the_tool_has_no_literal_triple_quote_in_its_own_docstring():
    """It broke twice that way, at import time, after the file looked written."""
    source = TOOL.read_text(encoding="utf-8")
    head = source[:source.index('"""', source.index('"""') + 3)]
    assert source.count('"""') % 2 == 0, "an odd number of triple quotes means one is unterminated"
    assert "Do not put a literal triple quote" in head


def test_the_measurement_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "12,090 lines" in source
    assert "12 occurrences" in source
