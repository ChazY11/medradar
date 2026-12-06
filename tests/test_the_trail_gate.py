"""One question a deploy has to settle: after this merge, does every page reach its source?

Round 318. `first_party_audit` says what is bare; `group_regression` says what the branch renders. Neither answers
it. `trail_gate.py` runs the audit and exits on one invariant.

Measured against the live deployment 2026-12-05:

    65 unlinked identifier(s) / missing assertion(s) across 8 page(s)     exit 1

    /trials?q=medtronic   16      /lineage               16
    /company?q=medtronic   3      /code?code=NGY          0  missing fda.gov
    /company?q=abbott      5      /code?code=GCJ          0  missing fda.gov
    /device?query=K213506 21      /preprints              2

And against a port with nothing on it:

    cannot say: none of 12 pages answered - is the service up?            exit 3

**Exit 3 is not a failure.** A merged branch on a host that is down is not evidence about the links; reporting it
as a defect would teach the reader to discount the tool. A *partial* outage is different: some pages answered, so
the ones that did are judged and the rest are named as cannot-say inside an exit-1 report.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import trail_gate  # noqa: E402


def _row(page: str, unlinked: int = 0, *, state: str = "ok", missing=None) -> dict:
    return {"page": page, "state": state, "unlinked": unlinked,
            "page_assertions_missing": missing or []}


def test_a_clean_site_passes():
    payload = {"rows": [_row("/"), _row("/trials?q=x")]}
    assert trail_gate.judge(payload) == 0


def test_one_bare_identifier_fails():
    payload = {"rows": [_row("/"), _row("/trials?q=x", 16)]}
    assert trail_gate.judge(payload) == 1


def test_a_missing_page_assertion_fails_even_with_no_identifiers():
    """`/code` has no identifier shape to flag - the product code is its own subject."""
    payload = {"rows": [_row("/code?code=GCJ", 0, missing=[{"needs": "fda.gov"}])]}
    assert trail_gate.judge(payload) == 1


def test_a_dead_host_is_cannot_say_not_a_defect():
    payload = {"rows": [_row("/", 0, state="unreachable"), _row("/x", 0, state="unreachable")]}
    assert trail_gate.judge(payload) == 3


def test_no_rows_is_cannot_say():
    assert trail_gate.judge({"rows": []}) == 3


def test_a_partial_outage_is_still_a_verdict():
    """Some pages answered, so the ones that did are judged; the rest are named inside the report."""
    payload = {"rows": [_row("/", 0), _row("/trials?q=x", 4), _row("/lineage", 0, state="unreachable")]}
    assert trail_gate.judge(payload) == 1


def test_the_gate_does_not_reimplement_the_audit():
    """One measurement, two readers - a second copy would drift (round 262)."""
    source = (ROOT / "tools" / "trail_gate.py").read_text(encoding="utf-8")
    assert "first_party_audit.py" in source
    assert "SHAPES" not in source, "the gate has its own shape list"
    assert "re.compile" not in source, "the gate has its own patterns"


def test_the_gate_says_the_number_it_decided_with():
    """The docstring carries the reading so a later reader can tell whether it has moved."""
    source = (ROOT / "tools" / "trail_gate.py").read_text(encoding="utf-8")
    assert "63 unlinked" in source


def test_the_document_gives_the_one_command_a_deploy_runs():
    text = (ROOT / "docs" / "radar" / "DEPLOYED_VS_BRANCH.md").read_text(encoding="utf-8")
    assert "tools/trail_gate.py" in text
    assert "退出码应当是 0" in text
    assert "`3` 不是失败" in text
