"""R50: /lineage 的链路 K 号做成设备页链接（前代与后继都点得进）."""
from __future__ import annotations

import json
import sys

sys.path.insert(0, ".")
from medradar.radar import pages as pages_module  # noqa: E402


def test_the_lineage_chain_and_successors_link_to_the_device_page(tmp_path, monkeypatch):
    radar = tmp_path / "radar"
    radar.mkdir()
    (radar / "k510_lineage.json").write_text(json.dumps({
        "stats": {"readable": 10, "filings_with_claims": 2, "edges": 2,
                  "edges_resolving_in_corpus": 2, "resolution_percent": 100.0},
        "edges": {"K213440": [{"parent": "K182600", "method": "substantial_equivalence", "confidence": "high"}],
                  "K220001": [{"parent": "K213440", "method": "substantial_equivalence", "confidence": "high"}]}},
        ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(radar))
    page = pages_module.lineage_page("K213440")
    assert 'href="/device?q=K182600"' in page
    assert 'href="/device?q=K220001"' in page
