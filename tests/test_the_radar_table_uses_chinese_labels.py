"""R48: /radar 表里的 record_type / change_state 给中文标签，英文原码保留；note 改中文."""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar.pages import radar_page  # noqa: E402


def _feed():
    return {
        "note": "This is a change MedRadar observed. A NEW row whose first_observed_at is in the "
                "INITIAL_DISCOVERY phase is a historical record that was already public when the "
                "source was switched on - it is not a new event.",
        "items": [
            {"observed_at": "2026-11-25T20:44:00", "first_observed_at": "2026-11-25T20:44:00",
             "source": "crossref", "change_state": "NEW", "record_type": "publication",
             "discovery_phase": "INCREMENTAL", "title": "A paper",
             "url": "https://example.org/a"},
            {"observed_at": "2026-11-25T20:44:00", "first_observed_at": "2026-11-25T20:44:00",
             "source": "openfda_maude", "change_state": "UPDATED", "record_type": "regulatory_record",
             "discovery_phase": "INCREMENTAL", "title": "A recall",
             "url": "https://example.org/b"},
        ],
    }


def test_the_record_type_and_change_state_carry_a_chinese_label():
    page = radar_page(feed=_feed(), stats={})
    assert "论文（publication）" in page
    assert "新发现（NEW）" in page
    assert "监管记录（regulatory_record）" in page
    assert "有更新（UPDATED）" in page


def test_the_note_is_chinese_not_the_english_api_sentence():
    page = radar_page(feed=_feed(), stats={})
    assert "这是我们观察到的一次变化" in page
    assert "This is a change MedRadar observed" not in page
