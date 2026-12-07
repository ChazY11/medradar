r"""A brief written at 07:04 must be visible at 07:05, not at 07:09.

Round 431. Measured on production 2026-12-08:

    07:04:24  medradar-daily wrote 2026-12-08.json · 35 items · linked 14 · 5/5 sources ok
    07:05:43  the homepage still read 「盘上最新的是 2026-12-07（昨天）……
              2026-12-08 这一天的简报还没有生成」

Both statements were wrong by then, and the reader the founder described - the one who opens MedRadar at ten past
seven - is exactly the reader who meets them.

The cause is the cache key, not the render: `/` was cached under a fixed `"home"` key for `PAGE_TTL = 300 s`. A clock
cannot know that the content changed; the brief's own file mtime can. That is the same trick `groups._cache_key`
uses for the store after round 394.

`_newest_brief_stamp()` is that identity, and it has one subtlety the ``"none"`` sentinel exists for: the empty case
must be its **own** key, or the first brief ever written would land in a cache entry created when there was nothing to
show.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import pages  # noqa: E402


def test_the_key_names_the_brief_and_its_mtime():
    stamp = pages._newest_brief_stamp()
    assert stamp == "none" or ":" in stamp


def test_the_key_is_stable_between_calls():
    """A key that changes on every call is not a cache key; it is a bypass."""
    assert pages._newest_brief_stamp() == pages._newest_brief_stamp()


def test_an_empty_directory_gets_its_own_key(monkeypatch):
    from medradar.radar import daily as daily_module

    monkeypatch.setattr(daily_module, "available_dates", lambda root=None: [])
    assert pages._newest_brief_stamp() == "none"


def test_the_home_route_no_longer_uses_a_fixed_key():
    """The defect was the constant, so a later simplification back to `"home"` must fail here."""
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert 'cached("home", PAGE_TTL' not in source
    assert "home:{_newest_brief_stamp()}" in source


def test_the_helper_sits_beside_the_ttl_it_complements():
    """Two rules about the same cache in two files will drift; keep them together."""
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert source.index("PAGE_TTL = 300.0") < source.index("def _newest_brief_stamp(")
    assert source.index("def _newest_brief_stamp(") - source.index("PAGE_TTL = 300.0") < 900
