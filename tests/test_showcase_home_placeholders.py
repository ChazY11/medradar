"""SHOWCASE-001 #1339: homepage search placeholders must not embed real record identifiers."""
from __future__ import annotations

import re

from medradar.radar.front import first_screen


def test_home_search_placeholders_do_not_embed_real_identifiers():
    html = first_screen()
    placeholders = re.findall(r'placeholder="([^"]*)"', html)
    assert placeholders
    for text in placeholders:
        assert not re.search(r"\b(?:K\d{6}|P\d{6}|NCT\d{8})\b", text), text
