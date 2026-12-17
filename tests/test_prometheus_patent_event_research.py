"""PROMETHEUS Round 46: high-confidence patent registry events enter strategic event research."""
from __future__ import annotations

import json

from medradar.radar.research import STRATEGIC_EVENT_KINDS
from medradar.radar.research_tasks import is_medtech_strategic_event


def test_patent_gate_accepts_registry_high_importance_and_rejects_noise():
    assert "patent" in STRATEGIC_EVENT_KINDS
    good = {"event_type": "patent", "source_id": "uspto_patents", "importance": 0.6,
            "extra_json": json.dumps({"industry_match": "registry", "patent_id": "US20250017598A1"})}
    assert is_medtech_strategic_event(good) is True
    weak = {"event_type": "patent", "source_id": "uspto_patents", "importance": 0.15,
            "extra_json": json.dumps({"industry_match": "unverified"})}
    assert is_medtech_strategic_event(weak) is False
    assert is_medtech_strategic_event({"event_type": "patent", "source_id": "uspto_patents"}) is False
