r"""The index check survives CRLF, and that is worth pinning because "fixing" it would break CI.

Git warned on the commit:

    warning: in the working copy of 'tools/README.md', CRLF will be replaced by LF the next time Git touches it

Measured 2026-12-06, three ways:

    committed blob        14,156 bytes   crlf 0    142 lines
    working copy          14,298 bytes   crlf 142
    `--stdout` captured   14,298 bytes   crlf 142   <- Windows text-mode stdout rewrites \n to \r\n

**So the CRLF is in two places that do not matter and absent from the one that does.** `--check` passes with the
working copy in CRLF (exit 0) *and* with the LF blob git stores, because both sides of the comparison go through text
mode:

  * `INDEX.read_text(encoding="utf-8")` applies universal newlines, so a CRLF file is read as LF
  * `render()` builds its string with explicit `\n`
  * `INDEX.write_text(..., newline="\n")` writes those `\n` unchanged

**The trap this test exists to prevent**: someone "optimising" `--check` to compare **bytes** would make CI red on
every run, because the checkout is LF and a regenerated file on a Windows dev box can be CRLF. The check must keep
comparing text.

**And a second measurement error of my own, same round**: the first comparison used PowerShell's `>` to capture
`--stdout`, which wrote UTF-16 and produced 27,466 bytes against 14,156 - a 94% difference that looked like a
generator bug and was the redirect. `subprocess.run(...).stdout` gives the real bytes.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "tools" / "governance" / "gen_tool_index.py"
INDEX = ROOT / "tools" / "README.md"


def _check() -> tuple[int, str]:
    result = subprocess.run([sys.executable, "-X", "utf8", str(GEN), "--check"],
                            capture_output=True, text=True, cwd=str(ROOT))
    return result.returncode, (result.stdout or "") + (result.stderr or "")


def test_the_check_passes_whatever_the_working_copy_newlines_are():
    """Right now this file may be CRLF in the working copy and LF in git; both must pass."""
    code, out = _check()
    assert code == 0, out


def test_the_comparison_is_text_not_bytes():
    """A byte comparison would be red on any Windows round - the checkout is LF, a rewrite can be CRLF."""
    source = GEN.read_text(encoding="utf-8")
    assert 'INDEX.read_text(encoding="utf-8")' in source
    assert "current != body" in source
    assert "read_bytes" not in source and "write_bytes" not in source


def test_the_writer_pins_lf():
    """So the committed file has one form, whatever platform generated it."""
    source = GEN.read_text(encoding="utf-8")
    assert 'newline="\\n"' in source


def test_universal_newlines_explain_why_both_forms_pass():
    """If this ever fails, the check has started comparing something other than text."""
    original = INDEX.read_bytes()
    try:
        # make the file CRLF on disk and confirm the check still passes
        INDEX.write_bytes(original.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        code, out = _check()
        assert code == 0, out
    finally:
        INDEX.write_bytes(original)


def test_the_measurement_is_recorded_with_the_stdout_trap():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "27,466" in source
    assert "UTF-16" in source
