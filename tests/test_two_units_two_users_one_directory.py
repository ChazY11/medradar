r"""Two units, two users, one directory - and the split is load-bearing.

Round 476. Measured 2026-12-08 while checking whether tomorrow's 07:03 brief would be able to write:

    medradar-daily.service       User=root             writes /srv/medradar/data/radar/daily/
    medradar-radar-web.service   User=medradar         reads it, 644 root:root

    drwxr-xr-x root:root        /srv/medradar/data/radar/daily
    -rw-r--r-- root:root        .../2026-12-08.json
    drwxr-xr-x medradar:medradar /srv/medradar/data/radar/voices

It is **not** a defect - root can write a root-owned directory, and the web user only reads, which 644 allows. But it is
the exact shape that broke the voices unit in round 467d: a unit running as `medradar` writing into a directory that
belongs to `root` gives

    PermissionError: [Errno 13] Permission denied: /srv/medradar/data/radar/voices/2026-12-08.json

after a fully successful fetch. So the split is written down here: if someone tidies `medradar-daily.service` to
`User=medradar` for consistency, the daily brief stops writing at 07:03 tomorrow and nothing else changes.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SYSTEMD = ROOT / "deploy" / "systemd"


def _unit(name: str) -> str:
    return (SYSTEMD / name).read_text(encoding="utf-8")


def test_the_daily_brief_runs_as_root():
    """If this changes to `medradar`, the 07:03 write fails against a root-owned directory."""
    unit = _unit("medradar-daily.service")
    assert re.search(r"^User=root$", unit, re.M), "the brief writes into /srv/medradar/data/radar/daily (root:root)"


def test_the_web_runs_as_the_medradar_user():
    assert re.search(r"^User=medradar$", _unit("medradar-radar-web.service"), re.M)


def test_the_voices_unit_names_the_chown_it_needs():
    """Measured 2026-12-08: the fetch succeeded and the write failed."""
    unit = _unit("medradar-voices.service")
    assert re.search(r"^User=medradar$", unit, re.M)
    assert "chown -R medradar:medradar /srv/medradar/data/radar/voices" in unit


def test_the_writer_names_the_directory_its_user_must_be_able_to_write():
    """The brief's unit does not name its output path - it lives in the shell script - so assert the split instead.

    Round 476 measured: `medradar-daily.service` is `User=root` and writes a root-owned
    `/srv/medradar/data/radar/daily`; `medradar-voices.service` is `User=medradar` and needed a `chown` on
    `/srv/medradar/data/radar/voices`. The pair is the contract.
    """
    assert re.search(r"^User=root$", _unit("medradar-daily.service"), re.M)
    assert "data/radar/voices" in _unit("medradar-voices.service")
