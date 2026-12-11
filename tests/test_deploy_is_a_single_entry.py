"""Two publishers must not overwrite each other's release.

Measured 2026-12-11 (round 298): the session on the development laptop and the autonomous
loop on the always-on machine both ran `tools/deploy.py` within a few minutes. Production's
`DEPLOYED_SHA` went `d231470b` → `05879051` in that window, each publisher reported success,
and whichever wrote last was the one people saw. Nothing was broken - which is exactly why
it needed a lock rather than a warning.

The lock lives in `tools/deploy_release.sh` (host side), not in the client: the competing
publishers are on different machines, so a client-local lock cannot see the other one.
"""

from __future__ import annotations

import pathlib

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "tools" / "deploy_release.sh"


def _text() -> str:
    return SCRIPT.read_text(encoding="utf-8")


def test_the_publish_script_takes_a_host_side_lock():
    text = _text()
    assert "flock -w 900 /tmp/medradar-deploy.lock" in text
    assert "MEDRADAR_DEPLOY_LOCKED" in text


def test_the_lock_re_executes_once_and_cannot_loop():
    """A re-exec that does not guard itself would fork until the machine gives up."""
    text = _text()
    assert 'if [ "${MEDRADAR_DEPLOY_LOCKED:-0}" != "1" ]' in text
    assert "export MEDRADAR_DEPLOY_LOCKED=1" in text


def test_the_lock_is_optional_when_flock_is_absent():
    """A host without util-linux must still be able to publish; failing closed here would
    turn a missing tool into a deploy outage."""
    text = _text()
    assert 'command -v flock >/dev/null 2>&1' in text


def test_the_script_still_starts_with_a_shebang_and_no_bom():
    raw = SCRIPT.read_bytes()
    assert raw[:2] == b"#!", raw[:8]
    assert not raw.startswith(b"\xef\xbb\xbf")
