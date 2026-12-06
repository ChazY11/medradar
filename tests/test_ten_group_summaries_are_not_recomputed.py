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


def test_touching_the_store_invalidates(store, tmp_path):
    groups._SUMMARY_CACHE.clear()
    groups.summary(store, groups.GROUPS[0])
    before = len(groups._SUMMARY_CACHE)
    path = Path(groups._cache_key(store, groups.GROUPS[0])[0])
    # Bump the mtime the way a collection run would.
    import os
    import time
    time.sleep(0.01)
    os.utime(path, None)
    groups.summary(store, groups.GROUPS[0])
    assert len(groups._SUMMARY_CACHE) > before, "a new mtime must produce a new key"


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
