r"""Two shapes the audit could not see, and eleven identifiers that were invisible as a result.

Round 315. `SHAPES` knew NCT, PMA, 510k and patent. `/preprints` links **seventy** PMC ids and the audit reported
`0 bare` for it - a zero about the shape list, not about the page. The same sentence rounds 306, 313 and 314 each
produced, now on the shape list itself.

**Both added patterns are precise**, which is why they are in and the three-uppercase one is not:

    PMC\d{6,9}                  matches PMC10356446 and PMC13713206, not PMC1
    10.\d{4,9}/[A-Za-z0-9…]     matches 10.1155/2021/2192913

Fed the earlier rejection sample - `ISO 13485, FDA, UDI, CFR 876.1500, 510(k), K213506` - they return one hit,
the real K number.

**What they revealed, measured on the deployed service:**

    /company?q=abbott        PMCID 0/5     had been reported 0/0
    /device?query=K213506    PMCID 0/2
    /preprints               PMCID 70/1 · DOI 0/1
    /                        PMCID 0/1     inside the sentence 「例如 PMC13713206」
    /paper?q=medtronic       PMCID 1/1     same sentence

    TOTAL  linked=1 -> 72   bare=57 -> 68   unlinked=64   failures=2

So eleven identifiers were invisible, and five of them sit on a company page.

**And the honest half**: `_first_party_url` has no `pmcid` and no `doi` kind either. The seventy links on
`/preprints` come from somewhere else. So `/company?q=abbott`'s five, `/device`'s two and `/preprints`' one are a
**code gap the branch does not fix** - adding a seventh linker shape is the next piece of work, not something the
merge carries over.

Two prose citations got capped excuses rather than a blanket page exemption: `PMC\d{6,9}` is precise enough that
「this page mentions one PMC id in a sentence」 is a statement worth making.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import first_party_audit  # noqa: E402

DOC = ROOT / "docs" / "radar" / "DEPLOYED_VS_BRANCH.md"

NOISE = "ISO 13485, FDA, UDI, CFR 876.1500, 510(k), K213506"


def _counts(text: str) -> dict[str, int]:
    return {name: len(pattern.findall(text)) for name, pattern in first_party_audit.SHAPES}


def test_pmcid_is_a_shape():
    assert _counts("PMC10356446 and PMC13713206")["PMCID"] == 2
    assert _counts("PMC1 is too short")["PMCID"] == 0


def test_doi_is_a_shape():
    assert _counts("10.1155/2021/2192913")["DOI"] == 1
    assert _counts("10.1/x")["DOI"] == 0


def test_the_noise_sample_still_returns_only_the_real_identifier():
    """The reason the three-uppercase pattern was rejected is that it cannot pass this."""
    found = {name: n for name, n in _counts(NOISE).items() if n}
    assert found == {"510k": 1}, found


def test_the_three_uppercase_shape_did_not_come_back():
    assert "product_code" not in [name for name, _p in first_party_audit.SHAPES]


def test_a_prose_citation_is_capped_not_excused_wholesale():
    """`/paper` names one PMC id in a sentence; a table row would still be a finding."""
    counts = {"PMCID": {"linked": 0, "bare": 1}}
    assert first_party_audit._excused("/paper?q=medtronic", counts) == {"PMCID"}
    heavy = {"PMCID": {"linked": 0, "bare": 5}}
    assert first_party_audit._excused("/paper?q=medtronic", heavy) == set()


def test_the_document_carries_the_corrected_total():
    text = DOC.read_text(encoding="utf-8")
    assert "bare=68" in text
    assert "unlinked=64" in text
    assert "57 变成 68" in text


def test_the_document_names_the_newly_visible_page():
    text = DOC.read_text(encoding="utf-8")
    assert "/company?q=abbott" in text
    assert "以前报 0/0" in text


def test_the_document_says_the_linker_also_lacks_the_shape():
    """The five on the company page are a code gap, not a deployment gap."""
    text = DOC.read_text(encoding="utf-8")
    assert "没有 `pmcid`、没有 `doi`" in text
    assert "分支上也修不了" in text
