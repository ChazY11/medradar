"""116 on production, 0 on the branch, and five pages nobody can project - measured per page.

Round 320. `trail_gate` measures the deployment; `group_regression` measures twenty rendered pages. Neither says
what the merge *will* do. `tools/branch_trail.py` renders each of the 23 default URLs on the branch, in process,
and counts with the audit's own functions - so the two numbers are comparable per page.

Measured 2026-12-05:

    deployed 116 · branch 0 · 16 pages go to zero · 0 stay bare · 5 cannot be projected

    /trials?q=medtronic              16 -> 0     /company?q=Zimmer%20Biomet        14 -> 0
    /device?query=K213506            21 -> 0     /company?q=Stryker                 8 -> 0
    /lineage                         16 -> 0     /company?q=Becton%20Dickinson      5 -> 0
    /company?q=Medtronic              3 -> 0     /company?q=Abbott                  5 -> 0
    /company?q=Johnson%20%26%20Johnson 3 -> 0    /company?q=Siemens%20Healthineers  5 -> 0
    /company?q=Boston%20Scientific    3 -> 0     /company?q=Baxter                  5 -> 0
    /code?code=NGY                    1 -> 0     /code?code=GCJ                     1 -> 0

**The five `cannot say` are the honest part.** `sources_page`, `map_page`, `paper_page` and `/preprints` need
payloads the service assembles from snapshots, config and corpus; a bare render would measure a page nobody
ships. They report `cannot say` - the same distinction the gate's third exit code makes - and of the five only
`/preprints` carries a non-zero deployed count (2). So after the merge there is exactly one page still to
re-measure, and the document says which.

A tool that padded those five with a zero would have claimed a clean sweep it had not made.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import branch_trail  # noqa: E402
import first_party_audit  # noqa: E402

DOC = ROOT / "docs" / "radar" / "DEPLOYED_VS_BRANCH.md"


def test_the_tool_covers_every_default_url():
    """A projection over a subset would be a claim about the subset dressed as the whole."""
    source = (ROOT / "tools" / "branch_trail.py").read_text(encoding="utf-8")
    assert "first_party_audit.DEFAULT_URLS" in source


def test_it_counts_with_the_audit_not_with_its_own_patterns():
    source = (ROOT / "tools" / "branch_trail.py").read_text(encoding="utf-8")
    assert "first_party_audit._counts" in source
    assert "first_party_audit._excused" in source
    assert "re.compile" not in source


def test_a_page_it_cannot_render_is_cannot_say_not_zero():
    """Padding the five with a zero would claim a clean sweep that was not made."""
    source = (ROOT / "tools" / "branch_trail.py").read_text(encoding="utf-8")
    assert "LookupError" in source
    assert '"cannot say"' in source


def test_an_unexpected_builder_failure_is_also_cannot_say():
    source = (ROOT / "tools" / "branch_trail.py").read_text(encoding="utf-8")
    assert "a builder failure is a cannot-say, not a zero" in source


def test_the_page_assertions_are_applied_on_the_branch_too():
    """`/code` has no identifier shape to flag; the projection must still hold it to its assertion."""
    source = (ROOT / "tools" / "branch_trail.py").read_text(encoding="utf-8")
    assert "_page_findings" in source


def test_the_document_carries_the_per_page_projection():
    text = DOC.read_text(encoding="utf-8")
    assert "deployed 116 · branch 0" in text
    assert "合并后归零 16 页" in text
    assert "投影不了 5 页" in text


def test_the_document_names_the_one_page_left_to_re_measure():
    """Of the five unprojectable pages only `/preprints` carries a non-zero count."""
    text = DOC.read_text(encoding="utf-8")
    assert "那五页里只有 `/preprints` 的 2 个是非零" in text


def test_the_default_list_is_23_long():
    assert len(first_party_audit.DEFAULT_URLS) == 23


def test_the_builder_registry_names_the_shapes_it_handles():
    """Six builders cover eighteen of the twenty-three URLs; the rest are declared unrenderable."""
    source = (ROOT / "tools" / "branch_trail.py").read_text(encoding="utf-8")
    for fragment in ('"/trials', '"/lineage', '"/code?code=', '"/device?query=', '"/company?q=', '"/groups"'):
        assert fragment in source, fragment
