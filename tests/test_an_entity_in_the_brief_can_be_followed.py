r"""The brief said where a company sits in the register; it did not let you go there.

Round 477. Founder's list includes 「用户能持续追踪一项重大企业事件」 and 「用户能将事件与已有研究证据关联」. Measured
2026-12-08 on `/daily/2026-12-08`: the archive block named the legal entity in a `<code>` tag —

    关联档案：DUNS 021717889
    注册表里名叫 BOSTON SCIENTIFIC CORPORATION 的那个法人有 11,596 台器械 · 108 个产品码

— and the only link in the whole block was the news article. `/company` existed the whole time and was reachable only by
typing the name into a box.

Measured after linking: `/company?q=BOSTON SCIENTIFIC CORPORATION` answers 200 with **8,940 visible characters** —
11,596 devices, **78,054** failure records, **855** trials, **250** papers — and it opens by saying
「这只是 波士顿科学 集团 的一个法人」 with a link to the group page. So one click from the row reaches the trial
history, the failure record and the literature for the company the row is about.

`duns` is accepted by the route and **ignored** (measured: `?duns=021717889` and `?duns=999999999` return the same
4,236 characters), so the link passes the name, which the route does resolve.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item():
    return {"event_id": "abc", "kind": "merger", "title": "X", "summary": "",
            "entity_name": "BOSTON SCIENTIFIC CORPORATION", "entity_duns": "021717889",
            "entity_context": {"devices": 11596, "codes": 108, "name": "BOSTON SCIENTIFIC CORPORATION",
                               "trials": 540, "recalls": 1466}}


def test_the_entity_is_a_link_to_its_company_page():
    out = daily._archive_block(_item())
    assert '/company?q=BOSTON%20SCIENTIFIC%20CORPORATION' in out


def test_the_link_replaces_the_inert_code_tag():
    """`<code>` said 「we know this name」; the reader could not act on it."""
    out = daily._archive_block(_item())
    assert "<code>BOSTON SCIENTIFIC CORPORATION</code>" not in out


def test_the_registry_reading_is_still_printed_beside_it():
    """The link must not replace the number it sits next to - rule 9: read at render time."""
    out = daily._archive_block(_item())
    assert "11,596" in out or "11596" in out


def test_the_route_accepts_what_the_link_sends():
    """Measured: `/company?q=…` answers 200; `duns` is accepted and ignored, so the link passes a name."""
    pages = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    route = pages[pages.index('@router.get("/company"'):]
    route = route[:route.index("\n    @router.get")]
    assert "q: str | None = Query(" in route
    assert _item()["entity_context"]["name"] in daily._archive_block(_item())
