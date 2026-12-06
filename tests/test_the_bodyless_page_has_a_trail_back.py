r"""`/preprints` had a link back at the bottom and no breadcrumb at the top.

Round 328, found by reading the other line's diff rather than its file list. Their round 86 added
`_bodyless_crumbs` after measuring that 「`/preprints` and `/paper` were the last two pages with no trail back」.
Measured on this line:

    _degraded_index_block   0 x _crumbs      (it is a block, not a page - correctly none)
    _bodyless_page          3 x layout(      and 0 x _crumbs

Three layout branches, none of them with a breadcrumb. The unavailable branch had a manual 「← 数据覆盖」 at the
bottom; the populated one had only that. So a reader who arrived from a search met an `<h1>` and had to scroll past
a 130-record list to find the way up.

**Both lines had the defect and only one had the repair** - which is the argument for reading their diff.

After the fix, all three branches render `首页 › 数据覆盖 › 只有元数据的论文`:

    corpus_absent   crumbs=YES
    corpus_empty    crumbs=YES
    populated       crumbs=YES

**A measurement mistake worth keeping**: my first check looked for `class="crumbs"` and reported NO on all three
even after the fix, because `_crumbs` emits `class="crumbs small muted"`. The regex was wrong, not the page - the
third time this session a count was about the wrong subject.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import pages  # noqa: E402

CRUMB = re.compile(r'<p class="crumbs[^"]*">(.*?)</p>', re.S)


def _branches() -> dict[str, str]:
    return {
        "corpus_absent": pages._bodyless_page({"available": False}),
        "corpus_empty": pages._bodyless_page(
            {"available": True, "rows": [], "by_status": {}, "total": 0, "corpus": "/x"}),
        "populated": pages._bodyless_page({"available": True, "rows": [], "by_status": {}, "total": 0}),
    }


def test_every_branch_of_the_page_has_a_breadcrumb():
    """Three layout calls; a reader landing on any of them needs a way up."""
    missing = [name for name, html in _branches().items() if not CRUMB.search(html)]
    assert missing == [], missing


def test_the_breadcrumb_names_the_parent_page():
    for name, html in _branches().items():
        match = CRUMB.search(html)
        assert match, name
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", match.group(1))).strip()
        assert "数据覆盖" in text, (name, text)
        assert "只有元数据的论文" in text, (name, text)


def test_the_breadcrumb_links_to_sources():
    for name, html in _branches().items():
        match = CRUMB.search(html)
        assert 'href="/sources"' in match.group(1), name


def test_the_page_still_keeps_its_bottom_link():
    """The breadcrumb is an addition, not a replacement - the bottom link is where a reader who finished wants it."""
    for name, html in _branches().items():
        assert '← 数据覆盖' in html, name


def test_the_block_helper_still_renders_no_breadcrumb():
    """`_degraded_index_block` returns a block; if it grew a crumb the page would show two."""
    assert not CRUMB.search(pages._degraded_index_block(per_group=1))
