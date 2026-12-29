"""Phase III 30-day matrix (2026-12-29): regulatory verb must match the actual decision.

Observed through MedRadar events API: 63/97 PMA records in the window were OK30 /
30-Day Notice yet titled 获 PMA 批准; DEN260005 (DENG) was titled 获 510(k) 清关."""
from __future__ import annotations

from medradar.intelligence.events.regulatory import _events_from_510k, _events_from_pma


def test_510k_clearance_still_says_clearance():
    ev = _events_from_510k([{"k_number": "K262831", "applicant": "Neurophet", "device_name": "AQUA", "decision_date": "2026-12-02", "decision_code": "SESE"}], window=30)[0]
    assert "获 510(k) 清关 K262831" in ev.title
    assert "De Novo" not in ev.title
    assert ev.event_type == "regulatory_approval"
    assert ev.extra["pathway"] == "510k"
    assert ev.extra["decision_code"] == "SESE"


def test_denovo_grant_is_not_published_as_510k_clearance():
    ev = _events_from_510k([{"k_number": "DEN260005", "applicant": "Cairn Surgical, Inc.", "device_name": "Breast Cancer Locator (BCL) System", "decision_date": "2026-12-10", "decision_code": "DENG"}], window=30)[0]
    assert "De Novo" in ev.title and "DEN260005" in ev.title
    assert "510(k) 清关" not in ev.title
    assert "De Novo" in ev.summary and "510(k) clearance" not in ev.summary
    assert ev.event_type == "regulatory_approval"
    assert ev.extra["pathway"] == "de_novo"


def test_pma_true_approval_keeps_approval_label():
    ev = _events_from_pma([{"pma_number": "P160035", "supplement_number": "S042", "applicant": "Berlin Heart, Inc.", "trade_name": "EXCOR Pediatric VAD", "decision_date": "2026-12-09", "decision_code": "APPR", "supplement_type": "Normal 180 Day Track"}], window=30)[0]
    assert "获 PMA 批准 P160035/S042" in ev.title
    assert ev.event_type == "regulatory_approval"
    assert ev.importance == 0.65
    assert ev.extra["regulatory_action"] == "approval"


def test_pma_30day_notice_is_not_called_an_approval():
    ev = _events_from_pma([{"pma_number": "P880086", "supplement_number": "S347", "applicant": "ABBOTT MEDICAL", "trade_name": "Verity", "decision_date": "2026-12-03", "decision_code": "OK30", "supplement_type": "30-Day Notice"}], window=30)[0]
    assert "PMA 30 天变更通知 P880086/S347" in ev.title
    assert "非批准" in ev.title
    assert "获 PMA 批准" not in ev.title
    assert "非批准" in ev.summary and "decision code OK30" in ev.summary
    assert ev.event_type == "other" and ev.importance == 0.35
    assert ev.extra["regulatory_action"] == "30day_notice"
    assert ev.extra["decision_code"] == "OK30"
