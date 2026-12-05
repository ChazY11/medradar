"""510(k) and PMA sit in one card and are not the same thing, and 「个批文号」 is not a record count.

Round 295, fourth round on the shape from 292-294. Two things the clearance card invited a reader to get
wrong:

**1. The two halves are on different bases and cannot be added.** 510(k) is counted by
`udi_premarket.labeler_duns` (a legal entity); PMA by `pma_approval.applicant` (a name pattern). They are also
different regulatory programmes - a product goes through one or the other - so 268 + 102 is not "370
clearances". The card listed them adjacent with no sentence saying so.

**2. 「个批文号」 counts original numbers, not records.** Measured from `pma_approval` directly, 2026-12-05:

    57,478 rows / 1,733 numbers      = 33.2 rows per number
    美敦力      102 numbers / 12,995 rows = 127.4 rows per number
    波士顿科学    83 numbers /  6,813 rows =  82.1 rows per number

Each PMA is amended repeatedly (S001, S002, ...), so 102 is 102 *original approvals* sitting on 12,995 records.

**And PMA was the one quantity `basis_check` never checked.** It has covered six quantities since the tool was
ported and the number computed on a different basis from all of them was the one missing. It now covers seven,
and the regression reads:

    basis_check         63 checks, 0 disagreements      (7 quantities x 10 groups)
    first_party_audit   10 pages, bare identifiers 0

**One measurement error this round is worth recording.** An ad-hoc census I wrote to size the supplement
density used a *hand-typed* pattern list and reported 雅培 at 117 where the page says 114. The real
`entity_patterns` for 雅培 is `('%ABBOTT%',)` - not `('%ABBOTT%', '%ST JUDE%')` - and four other groups
differ too (碧迪 has three BARD patterns plus two excludes, 西门子 uses `%SIEMENS HEALTHCARE%`, GE uses
`%GE MEDICAL SYSTEMS%`). The page and the store agreed at 114 all along; my census was the wrong number.

That is round 262's lesson for the fourth time, and the reason `basis_check` reads `entity_patterns` from the
module instead of carrying its own list: **a check that retypes the definition cannot detect a wrong
definition, and neither can a person.**
"""

from __future__ import annotations

import inspect
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import basis_check  # noqa: E402
from medradar.radar import groups  # noqa: E402
from medradar.radar.pages import group_page  # noqa: E402

GROUP = SimpleNamespace(label="美敦力", english="M", note="", key="美敦力", ir_url="")


def _text(clearances: int = 268, pma: int = 102) -> str:
    html = group_page(data={
        "group": GROUP, "available": True,
        "entities": [{"name": "M", "devices": 1}], "queries": [], "timeline": [],
        "devices": 1, "studies": 0, "reported": 0, "complete_keys": 0, "clearances": clearances,
        "clearance_coverage": {}, "failures": {"total": 0},
        "patents": {"held": 0, "sample": 980, "queries": [], "latest": []},
        "pma": {"numbers": pma, "available": True, "latest": []},
    })
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_card_says_the_two_halves_are_not_additive():
    text = _text()
    assert "这两半不能相加" in text
    assert "两个不同的上市通道" in text


def test_it_names_the_different_match_bases():
    text = _text()
    assert "labeler_duns" in text
    assert "申请人名" in text


def test_it_says_a_number_is_not_a_record_count():
    text = _text()
    assert "原始批文号，不是记录数" in text
    assert "57,478" in text
    assert "1,733" in text
    assert "33.2" in text


def test_a_group_with_neither_half_prints_no_such_note():
    assert "这两半不能相加" not in _text(clearances=0, pma=0)


def test_basis_check_now_covers_pma():
    keys = [key for key, _marker, _direction in basis_check.PROBES]
    assert "pma" in keys, "the one number computed on a different basis is not checked"
    # a required set, not an exact count: pinning `len == 7` broke the moment a requirement arrived in
    # round 298, and a test that breaks on a deliberate addition teaches nothing
    assert {"entities", "devices", "studies", "clearances", "failures", "patents", "pma"} <= set(keys)


def test_the_real_patterns_are_what_the_code_uses():
    """A hand-typed pattern list is how this round's own census got 雅培 wrong (117 vs 114)."""
    abbot = next(g for g in groups.GROUPS if g.key == "雅培")
    assert abbot.entity_patterns == ("%ABBOTT%",), abbot.entity_patterns
    source = inspect.getsource(basis_check._store_numbers)
    assert "entity_patterns" in source and "entity_excludes" in source
