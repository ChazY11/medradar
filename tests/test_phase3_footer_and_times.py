# -*- coding: utf-8 -*-
"""PHASE III round 6: real Chrome findings on the event library and the footer.

1. Event detail/trace printed raw DB ISO timestamps (2026-12-25T08:36:39+00:00) while the rest of the product
   speaks Beijing dates. _when() renders Beijing time at minute precision.
2. The footer said "部署 7 天前" after a file-level hot deploy on 2026-12-29 because build_info.read() measured the
   release directory mtime (created 2026-12-23). It now measures the newest source mtime, the same subject
   deploy_stamp.check already uses.
"""
import os
import time

from medradar.radar import build_info
from medradar.radar.event_library import _when


def test_when_converts_utc_iso_to_beijing_time():
    assert _when("2026-12-25T08:36:39+00:00") == "2026-12-25 16:36"
    assert _when("2026-12-29T06:38:02+00:00", zone=True) == "2026-12-29 14:38（北京时间）"
    assert _when("2026-12-25T20:00:00Z") == "2026-12-26 04:00"
    assert _when("2026-12-22") == "2026-12-22 00:00"
    assert _when("") == "—"
    assert _when(None) == "—"


def test_footer_age_uses_newest_source_not_directory_mtime(tmp_path, monkeypatch):
    root = tmp_path / "radar"
    release = root / "app"  # the resolved release tree this checkout reads through the symlink on the server
    pkg = release / "medradar" / "radar"
    pkg.mkdir(parents=True)
    pages = pkg / "pages.py"
    pages.write_text("# code\n", encoding="utf-8")
    (root / "DEPLOYED_SHA").write_text("abc1234def\n", encoding="utf-8")
    state_dir = tmp_path / "data"
    state_dir.mkdir()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(state_dir))
    now = time.time()
    # the release directory looks a week old, the source was written today
    os.utime(release, (now - 7 * 86400, now - 7 * 86400))
    os.utime(pages, (now - 300, now - 300))
    state = build_info.read(root=root, now=now)
    assert state["age_seconds"] is not None and state["age_seconds"] < 3600
    assert "今天部署" in build_info.footer_text(state)
    # no readable .py: fall back to the directory mtime rather than inventing freshness
    pages.unlink()
    (pkg / "__pycache__").mkdir()
    (pkg / "__pycache__" / "x.py").write_text("# bytecode stand-in, must be skipped\n", encoding="utf-8")
    os.utime(release, (now - 7 * 86400, now - 7 * 86400))
    fallback = build_info.read(root=root, now=now)
    assert fallback["age_seconds"] is not None and fallback["age_seconds"] > 6 * 86400
