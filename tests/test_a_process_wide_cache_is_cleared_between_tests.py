r"""A cache with no invalidation path is a test that depends on test order.

Round 458. **Measured, then fixed at the source.**

`medradar.radar.taxonomy.load_taxonomy` is `@lru_cache(maxsize=4)` - process-wide, keyed by configuration directory -
and `clear_cache()` was defined and called by **nobody**, by a grep over `tests/`, `medradar/` and `tools/`.
Roughly **70 call sites in 18 test files** read it.

That is the shape of K-57: `test_a_second_run_with_no_changes_reports_no_change_and_writes_nothing_new` failed
**once in two full runs** and passed **8 of 8** alone, with a function-scoped `tmp_path` fixture and no clock-dependent
data. Whichever test asks first decides what every later test in that process sees.

The fix is in `tests/conftest.py` (autouse), not in the one test that happened to fail, because eighteen files share
the cache. This file asserts the mechanism exists and is wired, and that it cannot silently stop working:

* `clear_cache` is reachable and actually clears;
* the conftest fixture is `autouse=True`;
* `conftest.py` exists at all - an autouse fixture in a file pytest does not collect is a comment.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import taxonomy  # noqa: E402


def test_clear_cache_really_clears():
    """It must empty the `lru_cache`, not merely exist."""
    first = taxonomy.load_taxonomy()
    assert taxonomy.load_taxonomy.cache_info().currsize > 0
    taxonomy.clear_cache()
    assert taxonomy.load_taxonomy.cache_info().currsize == 0
    assert taxonomy.load_taxonomy() is not first


def test_the_conftest_exists_and_is_autouse():
    conftest = ROOT / "tests" / "conftest.py"
    assert conftest.is_file(), "an autouse fixture in a file pytest does not collect is a comment"
    text = conftest.read_text(encoding="utf-8")
    assert "@pytest.fixture(autouse=True)" in text
    assert "taxonomy.clear_cache()" in text


def test_the_conftest_clears_the_masthead_cache_too():
    """Round 445's ten-minute cache is the same shape: a value one test can leave for another."""
    text = (ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert "_COUNTS_CACHE = None" in text


def test_a_cached_taxonomy_is_not_shared_by_identity_across_clears():
    """The failure mode: two tests hold the same object and one mutates it."""
    a = taxonomy.load_taxonomy()
    taxonomy.clear_cache()
    b = taxonomy.load_taxonomy()
    assert a is not b
