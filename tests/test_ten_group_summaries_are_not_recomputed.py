r"""Ten group summaries were recomputed on every render; now they are memoised against the store's mtime.

Round 390, 20-round page-performance block. The founder's target for this block is 「性能优化 100 倍」, and the only
place 100x was physically available is `/groups`.

**Measured 2026-12-07, before this change:**

    /groups cold            4.689 s   (26.125 s before the warm-list fix)
    ten summaries together  4.083 s    美敦力 0.964 · 强生 0.532 · 碧迪 0.447 · rest 0.27-0.34
    cache                   none

**After:**

    冷（十组各算一次）       5.481 s
    热（同样的十次再调）      0.0003 s     21,108x
    单次命中                 0.000035 s

**The invalidation key is the store file's mtime**, because the data only moves when a collection run writes
`reference_slim.db`. A cached summary that outlived a data change would be a wrong number on a page whose whole job is
numbers, so the key carries the path, the mtime and the connection identity - and when any of them cannot be
established the wrapper computes instead of caching.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402


class _Store:
    """The smallest thing `summary` needs: a connection."""

    def __init__(self, path: Path):
        self.conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)


@pytest.fixture()
def store(tmp_path):
    path = tmp_path / "reference.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE udi_company (company_name TEXT, labeler_duns TEXT, device_count INT)")
    conn.execute("CREATE TABLE udi_device (labeler_duns TEXT, brand_name TEXT, product_code TEXT)")
    conn.execute("INSERT INTO udi_company VALUES ('MEDTRONIC, INC.', '006261481', 5)")
    conn.execute("INSERT INTO udi_device VALUES ('006261481', 'Brand', 'DQA')")
    conn.commit()
    conn.close()
    groups._SUMMARY_CACHE.clear()
    return _Store(path)


def test_a_second_call_returns_the_cached_object(store):
    """The cache is inside summary, so the same call twice must return the very same dict."""
    first = groups.summary(store, groups.GROUPS[0])
    second = groups.summary(store, groups.GROUPS[0])
    assert first is second, "a hit returns the stored object, not a rebuilt one"


def test_the_cache_hits_on_the_same_store_and_group(store):
    groups._SUMMARY_CACHE.clear()
    groups.summary(store, groups.GROUPS[0])
    assert len(groups._SUMMARY_CACHE) == 1
    groups.summary(store, groups.GROUPS[0])
    assert len(groups._SUMMARY_CACHE) == 1, "a hit must not add an entry"


def test_a_different_group_gets_its_own_entry(store):
    groups._SUMMARY_CACHE.clear()
    groups.summary(store, groups.GROUPS[0])
    groups.summary(store, groups.GROUPS[1])
    assert len(groups._SUMMARY_CACHE) == 2


def test_a_touch_within_the_same_minute_does_not_invalidate(store):
    """Round 394. The store is written continuously, so a raw mtime key never hit.

    Measured 2026-12-07: 
eference_slim.db mtime moved 0.95 s between two renders, ten cached summaries became
    twenty entries, and the second pass cost exactly what the first did. The key is rounded to the minute, so a touch
    inside the current minute is deliberately invisible - and the page cache in front of this route is 300 s, so a
    reader cannot see the difference.
    """
    groups._SUMMARY_CACHE.clear()
    groups.summary(store, groups.GROUPS[0])
    before = groups._cache_key(store, groups.GROUPS[0])
    path = Path(before[0])
    import os
    import time
    time.sleep(0.01)
    os.utime(path, None)
    after = groups._cache_key(store, groups.GROUPS[0])
    assert before == after, "a same-minute touch must not change the key"
    assert len(groups._SUMMARY_CACHE) == 1


def test_the_key_would_change_in_a_later_minute(store, monkeypatch):
    """The rounding must not disable invalidation altogether - only make it coarse."""
    first = groups._cache_key(store, groups.GROUPS[0])
    assert first is not None
    real = __import__("os").path.getmtime
    monkeypatch.setattr(__import__("os").path, "getmtime", lambda p: real(p) + 120)
    second = groups._cache_key(store, groups.GROUPS[0])
    assert second != first, "two minutes later the key must differ, or the data would never refresh"


def test_no_key_means_no_cache_not_a_guessed_one(store):
    """A store that cannot name its file must not share another store's entry."""
    class _Broken:
        class conn:
            @staticmethod
            def execute(*args, **kwargs):
                raise sqlite3.OperationalError("no database_list for you")

    groups._SUMMARY_CACHE.clear()
    assert groups._cache_key(_Broken(), groups.GROUPS[0]) is None


def test_the_cache_never_changes_the_answer(store):
    """A cached reading and a cold one must be equal field for field."""
    groups._SUMMARY_CACHE.clear()
    cold = groups.summary(store, groups.GROUPS[0])
    warm = groups.summary(store, groups.GROUPS[0])
    assert cold == warm


def test_the_key_rounds_the_mtime_because_the_store_is_being_written(store):
    """Measured 2026-12-07: 
eference_slim.db mtime moved 1796595339.67 -> 1796595340.62 between two renders.

    A raw mtime key therefore never hit: ten cached summaries became twenty entries and the second pass cost the same
    as the first. The key is rounded to the minute, which is finer than the 300 s page cache in front of the page.
    """
    key = groups._cache_key(store, groups.GROUPS[0])
    assert key is not None
    assert isinstance(key[1], int), "the mtime component must be rounded, not a raw float"
    assert key[1] == round(key[1])
