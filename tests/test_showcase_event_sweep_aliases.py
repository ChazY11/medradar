"""SHOWCASE-001 #1339: legacy sub-source rows merge into current event sweep parent ledger."""
from datetime import datetime, timedelta, timezone

from tools.ops.events_status import summarise


def _stamp(hours_ago):
    return (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()


def test_legacy_sub_source_rows_use_current_parent_success():
    now = datetime.now(timezone.utc)
    rows = [
        {'at': _stamp(200), 'source': 'news_mdo', 'ok': True},
        {'at': _stamp(200), 'source': 'uspto_patents', 'ok': True},
        {'at': _stamp(1), 'source': 'news', 'ok': True},
        {'at': _stamp(1), 'source': 'patents', 'ok': True},
    ]
    report = summarise(rows, now=now, max_age_hours=6, cadences={'news': 2, 'patents': 2})
    assert report['stale'] == []
    assert set(report['sources']) == {'news', 'patents'}
    assert report['sources']['news']['last_ok_at'] is not None
