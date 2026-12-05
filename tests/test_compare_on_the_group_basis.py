"""`/compare?q=美敦力,强生,波士顿科学` produced an empty page, and two zeros lied on the way out.

Round 289, porting the deployed line's round 76 (`470dd367`) and its two `test(basis)` checks. Three things in
one commit, and each is a separate failure:

1. **The comparison resolved names through the alias table before looking.** 强生 became "Johnson", which
   matched `JOHNSON & JOHNSON SURGICAL VISION` - a 3-device subsidiary - so the page compared one legal entity
   instead of the group, and with the two others unmatched the table came out empty. That is round 66's
   mis-landing reintroduced by resolving before looking. The fix reverses the substitution for any name that
   is a group's alias: measured `lookup` returns `search_as` = `Medtronic` / `Johnson` / `Boston Scientific`
   for the three, and all ten groups map back.

2. **`papers: None` rendered as 0.** A group has no defined paper basis, so the honest cell is a dash; printing
   0 says "no research" about companies with thousands of papers. `cell()` and `_cell_for()` both guard it now.

3. **A Chinese group name in the render-phase label raised `UnicodeEncodeError`.** The label travels in the
   `X-Render-Phases` header and HTTP headers are latin-1 - so the page became a 500 rather than a comparison.
   The label is a position now.

Rendered after the port, with one group row and one company row:

    指标   美敦力（14 个法人） … BAUERFEIND AG … 领先 1 项
    相关论文   — 不比较   12

`— 不比较` on the group column, the real number on the company column, and the group label carries its entity
count so a reader can see the basis changed.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402
from medradar.radar.aliases import lookup  # noqa: E402
from medradar.radar.pages import compare_page  # noqa: E402

GROUP = SimpleNamespace(label="美敦力", english="Medtronic", note="", key="美敦力", ir_url="")


def _group_row(**overrides) -> dict:
    row = {
        "found": True, "company_name": "美敦力（14 个法人）", "query": "美敦力",
        "devices": 98258, "clearances": 268, "failures": 277123, "trials": 1682,
        "patents": 178, "papers": None, "clearances_unlinked": False, "group": GROUP,
    }
    row.update(overrides)
    return row


COMPANY_ROW = {
    "found": True, "company_name": "BAUERFEIND AG", "query": "Bauerfeind",
    "devices": 120, "clearances": 3, "failures": 40, "trials": 2,
    "patents": 5, "papers": 12, "clearances_unlinked": False,
}


def _text(*rows) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", compare_page(companies=list(rows))))


def test_a_group_paper_cell_is_not_a_zero():
    """A group has no paper basis; 0 would say "no research"."""
    text = _text(_group_row(), COMPANY_ROW)
    assert "不比较" in text
    assert "0" != text.split("相关论文")[1].strip()[:1], "the group paper cell printed a number"


def test_the_company_paper_cell_still_prints_its_number():
    text = _text(_group_row(), COMPANY_ROW)
    paper_block = text.split("相关论文")[1][:40]
    assert "12" in paper_block, paper_block


def test_the_group_label_carries_its_entity_count():
    """The basis changed, and the label is where a reader finds that out."""
    text = _text(_group_row(), COMPANY_ROW)
    assert "（14 个法人）" in text


def test_every_group_alias_reverses_to_its_key():
    """The reversal map the router builds - the thing that stops 强生 becoming JOHNSON & JOHNSON SURGICAL VISION."""
    mapping: dict[str, str] = {}
    for group in groups.GROUPS:
        for hit in lookup(group.key):
            if hit.get("search_as"):
                mapping[str(hit["search_as"]).lower()] = group.key
    for typed, expected in (("medtronic", "美敦力"), ("johnson", "强生"),
                            ("boston scientific", "波士顿科学"), ("stryker", "史赛克")):
        assert mapping.get(typed) == expected, (typed, mapping.get(typed))


def test_a_zero_clearance_group_keeps_its_explanation():
    """Round 275's sentence came from `clearances_unlinked`; the compare row must carry the flag."""
    text = _text(_group_row(clearances=0, clearances_unlinked=True,
                            company_name="波士顿科学（3 个法人）"), COMPANY_ROW)
    assert "未关联" in text or "未测到" in text


def test_the_render_phase_label_is_not_a_group_name():
    """HTTP headers are latin-1; a Chinese name there is a 500, not a comparison."""
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert 'with _phases.phase(f"company:{position}")' in source
    assert 'with _phases.phase(f"company:{str(name)[:14]}")' not in source
