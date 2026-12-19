"""SHOWCASE-001 #1335: sources source-health table sits in a local horizontal scroll region."""
from __future__ import annotations

import pathlib


def test_sources_health_table_has_scroll_region_and_hint():
    source = (pathlib.Path(__file__).resolve().parents[1] / 'medradar' / 'radar' / 'pages.py').read_text(encoding='utf-8')
    assert 'aria-label="雷达源健康表，可横向滚动"' in source
    assert '宽表可左右滑动/横向滚动查看全部列。' in source
    assert 'overscroll-behavior-inline:contain' in source
