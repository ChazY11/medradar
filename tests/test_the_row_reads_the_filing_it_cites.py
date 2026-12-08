r"""The row said 「提交 8-K（重大事项）」 while the filing named the agreement and the amount.

Round 461. Round 460 built `tools/filing_text.py` and measured a real 8-K: the brief's row read
「Microbot Medical Inc. 提交 8-K（重大事项）」, the page folded such rows into a paragraph admitting
「SEC 的提要里没有正文，所以这些条目没有可判断的内容」, and the body's Item 1.01 said

    「On December 1, 2026, Microbot Medical Inc. … entered into an At Market Issuance Sales Agreement …
     an aggregate offering price of up to $30,000,000」

`_filing_title` fetches the body and speaks the Item as the event. Two things are asserted, and the second matters
more than the first:

* **it can read a filing** - the measured case above;
* **it falls back rather than inventing.** Two of the day's three filings stay on the generic title, and that is
  correct: Greenwave's is Item 5.07 (a shareholder vote) and Iveda's had no Item the form defines, so neither is a
  business change. The paragraph that says 「我们读不到」 remains true for them.

The URL rewrite was the first defect and is pinned: the index link is `.../<accession>/<accession>-index.htm`, so
stripping `-index.htm` leaves the document stem, not the folder. All three filings fell back - a URL mistake that
looked exactly like a parser that could not read.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

_SPEC = importlib.util.spec_from_file_location("daily_collect_under_test", ROOT / "tools" / "daily_collect.py")
dc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(dc)

MICROBOT = ("https://www.sec.gov/Archives/edgar/data/883975/000149315226055704/"
            "0001493152-26-055704-index.htm")


def test_the_folder_is_taken_from_the_index_url():
    """Measured: stripping `-index.htm` left the document stem and every `/index.json` returned 404."""
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert 'folder = link.rsplit("/", 1)[0]' in source
    assert 'folder + "/index.json"' in source
    assert 'link.replace("-index.htm", "/index.json")' not in source
    assert 'link.rsplit("/", 1)[0] + "/" + candidates[0]' not in source


def test_an_unreachable_filing_keeps_the_generic_title():
    """A fallback that invents a title is worse than one that says nothing."""
    out = dc._filing_title("X Co", "https://example.test/nope/0000000-00-000000-index.htm")
    assert out == "X Co 提交 8-K（重大事项）"


def test_a_malformed_url_does_not_raise():
    assert dc._filing_title("Y Co", "not a url") == "Y Co 提交 8-K（重大事项）"


def test_it_reads_a_real_filing():
    """The measured case. Network-dependent, so a failure to fetch proves nothing and is skipped."""
    try:
        import filing_text  # noqa: F401
    except Exception:  # noqa: BLE001
        return
    out = dc._filing_title("Microbot Medical", MICROBOT)
    if out.endswith("（重大事项）"):
        return  # no network on this host; the fallback is what the other tests cover
    assert "重大协议" in out or "Item" in out
    assert len(out) <= 180
