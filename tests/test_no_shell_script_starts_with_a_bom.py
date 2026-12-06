r"""No shell script or systemd unit in this repository may start with a BOM, and none may carry CRLF.

Round 365, and this defect was **live in production for four hours** before it was caught.

`Set-Content -Encoding UTF8` under Windows PowerShell writes a **byte-order mark**. A file whose first bytes are
`EF BB BF` followed by `#!/bin/sh` is not executable - the shebang is not the first line, so the kernel cannot find an
interpreter:

    /srv/medradar/intel/daily_brief.sh: line 1: ﻿#!/bin/sh: No such file or directory
    systemctl show medradar-daily.service -p Result -p ExecMainStatus --value
      exit-code
      203                      # SD_EXIT_EXEC - the binary could not be executed

The timer was enabled, the unit was installed, `systemctl list-timers` showed a next run, and the whole thing would
have failed at 07:00 every morning with one journal line and no brief. Three files were affected:
`deploy/intel/daily_brief.sh`, `deploy/systemd/medradar-daily.service`, `deploy/systemd/medradar-daily.timer` - all
three written the same way, by the same tool.

**Why a test and not a note.** The deploy script copies `deploy/intel/*.sh` verbatim over the installed copy, so a
regression here silently reintroduces the failure on the next release. `AGENTS.md` records the instrument (PowerShell's
`Set-Content` adds a BOM); this test makes the instrument impossible to forget.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOM = b'\xef\xbb\xbf'


def _files() -> list[Path]:
    out = []
    for pattern in ('deploy/**/*.sh', 'tools/*.sh', 'deploy/**/*.service', 'deploy/**/*.timer',
                    'deploy/**/*.rules'):
        out.extend(path for path in ROOT.glob(pattern) if path.is_file())
    return sorted(set(out))


def test_there_are_files_to_check():
    """A guard over an empty set passes for the wrong reason."""
    assert len(_files()) >= 20, len(_files())


def test_no_executable_text_starts_with_a_bom():
    offenders = []
    for path in _files():
        raw = path.read_bytes()
        if raw.startswith(BOM):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == [], 'a BOM makes the shebang unreadable: ' + ', '.join(offenders)


def test_no_executable_text_carries_crlf():
    """`\\r` in a shebang is the same failure by another route, and in a unit file it ends up inside a value."""
    offenders = []
    for path in _files():
        if b'\r\n' in path.read_bytes():
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == [], 'CRLF in a shell script or unit: ' + ', '.join(offenders)


def test_the_daily_runner_starts_with_its_shebang():
    """The specific file that failed, asserted directly so the message names it."""
    runner = ROOT / 'deploy' / 'intel' / 'daily_brief.sh'
    assert runner.exists()
    raw = runner.read_bytes()
    assert raw.startswith(b'#!/bin/sh'), raw[:16]
    assert not raw.startswith(BOM)


def test_the_daily_units_start_with_a_section_header():
    for name in ('medradar-daily.service', 'medradar-daily.timer'):
        raw = (ROOT / 'deploy' / 'systemd' / name).read_bytes()
        assert raw.startswith(b'[Unit]'), (name, raw[:16])


def test_the_manifest_records_this_instrument():
    """The failure was made by a tool, so the tool's behaviour has to be written down where the next agent reads."""
    agents = (ROOT / 'AGENTS.md').read_text(encoding='utf-8')
    assert 'BOM' in agents, 'AGENTS.md should name the PowerShell BOM'
