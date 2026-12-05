"""The page and the store must agree, and the store side must be computed independently.

Round 288, porting `tools/basis_check.py` from the deployed line's round 73. It exists because five rounds of
this programme found the same defect by luck - a number on a page computed on a different basis than the number
it is compared against:

    round 59   `/answer` said 279 trials; the table has 279 **rows** for 141 studies
    round 67   a company page said 「1 个在研试验」; the group had 1,678
    round 71   J&J patents counted 115 on the search names and 219 on the device name family
    round 72   「强生 23 个法人」 counted DUNS rows; the register has 21 names
    round 274  「批文 268 个」 was the 510(k) half; the PMA half is another 102

Measured on the box 2026-12-05, ten groups x four quantities:

    first run   36 checks, **3 disagreements**, all Zimmer Biomet
                   entities 19 vs 24 · devices 133,737 vs 133,864 · clearances 297 vs 299
    after fix   36 checks, **0 disagreements**

**All three were the check's fault, not the page's** - and that is the lesson worth keeping. `_store_numbers`
built its condition from `entity_patterns` and omitted `entity_excludes`, so `%BIOMET%` also caught
BIOMETRICS: measured, five names and 127 devices (`… LIMITED` 52, `PRECISION BIOMETRICS` 50,
`IMAGING BIOMETRICS` 16, `Bruin Biometrics` 6, `MEDASENSE BIOMETRICS` 3) - exactly the 133,864 - 133,737 gap.
A store-side recomputation that drops a clause the page has is not independent, it is wrong, and this is the
check whose whole purpose is catching a number computed on the wrong basis.

The original hardcoded three groups as literals on purpose so a change in `groups.py` would make the check
fail. That intent is kept and the maintenance cost is not: the names come from `groups.GROUPS` and the
**patterns are fingerprinted** (`PATTERN_DIGEST`), so drift still surfaces as a mismatch - measured
`7100ab6d79f56b53` - without ten tuples to hand-edit.
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import basis_check  # noqa: E402
from medradar.radar import groups  # noqa: E402


def test_the_store_side_applies_the_exclusions():
    """The first run's three false positives all came from omitting these."""
    source = inspect.getsource(basis_check._store_numbers)
    assert "entity_excludes" in source, (
        "the store side stopped applying entity_excludes - %BIOMET% then catches BIOMETRICS and the check "
        "reports a disagreement that is its own")
    assert "NOT (" in source


def test_the_patterns_digest_matches_the_module():
    assert basis_check._patterns_digest(groups) == basis_check.PATTERN_DIGEST, (
        "group patterns changed; run --record-digest and paste the value, because a check that silently "
        "follows the definition it is supposed to be checking cannot detect a wrong definition")


def test_the_digest_notices_a_change():
    class Fake:
        pass

    original = groups.GROUPS
    try:
        broken = tuple(type(g)(**{**g.__dict__, "entity_patterns": g.entity_patterns + ("%TEST%",)})
                       for g in original[:1]) + original[1:]
        import types
        fake = types.SimpleNamespace(GROUPS=broken)
        assert basis_check._patterns_digest(fake) != basis_check.PATTERN_DIGEST
    finally:
        groups.GROUPS = original


def test_an_unreadable_store_is_cannot_say_not_a_pass(tmp_path):
    result = basis_check.audit(base="http://127.0.0.1:1", db=str(tmp_path / "none.db"), pages=None)
    assert result["verdict"] == "unknown"
    assert "找不到库" in str(result["reason"])


def test_each_probe_has_a_marker_that_appears_on_the_page():
    """A probe whose marker never matches silently contributes nothing - a check that cannot fail."""
    from medradar.radar.pages import group_page
    from types import SimpleNamespace

    group = SimpleNamespace(label="美敦力", english="Medtronic", note="", key="美敦力", ir_url="")
    html = group_page(data={
        "group": group, "available": True,
        "entities": [{"name": "M", "devices": 1}], "queries": [
            {"key": "MEDTRONIC", "studies": 5, "reported": 5, "fetched": 5, "complete": True,
             "generic": False, "recent": []}],
        "timeline": [], "devices": 7, "studies": 5, "reported": 5, "complete_keys": 1,
        "clearances": 9, "clearance_coverage": {}, "failures": {"total": 11},
        "patents": {"held": 13, "sample": 980, "queries": [], "latest": []},
        "pma": {"numbers": 2, "available": True, "latest": []},
    })
    text = basis_check._plain(html)
    hit = basis_check._page_numbers(text)
    for key, _marker, _direction in basis_check.PROBES:
        assert key in hit, "%s: no number found for its marker" % key
