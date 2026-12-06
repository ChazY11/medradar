r"""Audit 19/20 - gate 14, written down with the reason it cannot run in CI.

The standing question after every fix is 「谁跑它、从哪儿跑」. Measured 2026-12-06 for both tools this audit added:

    .github/workflows/governance.yml   7 jobs: state · views · frozen · licence · links · rule-audit · kernel
    tools/fda_id_check.py              needs the **3.74 GB** reference store to render the ten pages first
    tools/anchor_check.py              needs to know which anchor the editor is about to use

**Neither can be a CI gate**, and the two reasons are different: one needs data a runner does not have, the other
needs context that only exists at edit time. `QUALITY_GATES.md` now carries gate 14 with its reading (53/53,
2026-12-06) **and a section saying it is a local gate**, because a check nobody runs that still gets counted as
coverage is worse than no check.

What makes it worth writing down anyway: it answers the user's first requirement mechanically. `accessdata.fda.gov`
returns **400 behind an Akamai challenge** to this host, so 55 of the 113 outbound links cannot be verified the way a
reader would verify them. The same 53 K/P numbers resolve **53/53 through openFDA**. Without this row 「网页跳转做好」
would be a claim with no instrument behind it - which is the failure mode of gates 11 and 12, both of which name a
`--require` threshold that only rises.

**And the gate's own limitation is part of the gate.** A row that says 「53/53」 without saying 「not in CI, needs the
3.74 GB store」 would be exactly the kind of half-truth this twenty-round audit spent nineteen rounds cataloguing.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATES = ROOT / "QUALITY_GATES.md"


def _text() -> str:
    return GATES.read_text(encoding="utf-8")


def test_gate_fourteen_exists_with_a_command_and_a_reading():
    text = _text()
    assert "| 14 |" in text
    assert "tools/fda_id_check.py" in text
    assert "53/53" in text


def test_the_gate_says_it_is_local():
    assert "第一手来源可达（本机，有库时）" in _text()


def test_the_reason_it_cannot_run_in_ci_is_measured():
    text = _text()
    assert "3.74 GB" in text
    assert "governance.yml" in text


def test_the_seven_ci_jobs_are_named():
    """The claim 「none of them can host it」 is checkable because the list is here."""
    text = _text()
    for job in ("`state`", "`views`", "`frozen`", "`licence`", "`links`", "`rule-audit`", "`kernel`"):
        assert job in text, job


def test_the_tool_the_gate_names_exists():
    assert (ROOT / "tools" / "fda_id_check.py").exists()


def test_the_alternative_was_rejected_in_writing():
    """A check nobody runs still gets counted as coverage - so say which it is."""
    assert "a check that nobody runs still gets counted as coverage" in _text()
