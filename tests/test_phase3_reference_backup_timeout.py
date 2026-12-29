# -*- coding: utf-8 -*-
"""Round 18: reference-store backup needs more than 45 minutes on a loaded 2-vCPU box.

tc journal: medradar-reference-backup.service started 2026-12-27 02:53:43 CST and was killed by timeout at 03:38:43 (45min, status 15)
while the 3.6 GB store was being copied under disk pressure. The newest backup copy is verified by backup_reference.py only after the
copy completes, so a too-short ceiling turns a slow-but-valid backup into a red unit with no refresh. 90 minutes is the ceiling.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNIT = ROOT / "deploy" / "ops" / "medradar-reference-backup.service"


def _timeout_seconds(text: str) -> int:
    import re
    m = re.search(r"^TimeoutStartSec=(.+)$", text, re.M)
    assert m, "TimeoutStartSec missing"
    raw = m.group(1).strip()
    if raw.endswith("min"):
        return int(raw[:-3]) * 60
    if raw.endswith("h"):
        return int(raw[:-1]) * 3600
    return int(raw)


def test_reference_backup_timeout_is_at_least_90_minutes_and_retention_unchanged():
    text = UNIT.read_text(encoding="utf-8")
    assert _timeout_seconds(text) >= 90 * 60, _timeout_seconds(text)
    assert "TimeoutStartSec=90min" in text
    assert "backup_reference.py --keep 1 --json" in text     # retention stays 1: disk is the binding constraint
    assert "SuccessExitStatus=0" in text
