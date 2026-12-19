"""SHOWCASE-001 #1336: /ops shows the stable HTTPS entry and archives legacy tunnel instructions."""
from __future__ import annotations

import json
import pathlib

from medradar.radar import pages


def test_stable_domain_ready_reads_domain_state(tmp_path):
    (tmp_path / "domain_state.json").write_text(json.dumps({"ready": True}), encoding="utf-8")
    assert pages._stable_domain_ready(tmp_path) is True
    (tmp_path / "domain_state.json").write_text(json.dumps({"ready": False}), encoding="utf-8")
    assert pages._stable_domain_ready(tmp_path) is False


def test_ops_archives_legacy_tunnel_and_requires_stable_heading():
    source = pathlib.Path(pages.__file__).read_text(encoding="utf-8")
    assert "当前公开入口：" in source
    assert "历史/备用动态隧道记录（不是当前入口）" in source
    assert "_entry_ask = \"\" if _stable_ready else _access_ask_block()" in source
    assert "{_entry_ask}" in source
