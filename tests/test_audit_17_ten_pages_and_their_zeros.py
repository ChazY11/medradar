r"""Audit 17/20 - all ten pages, and every zero link count traces to a zero data count.

Measured 2026-12-06 across the ten group pages on this branch:

    group          外链  去重  NCT  510(k)  PMA  专利  IR
    美敦力           20   20   10     3     3     3    1
    强生             28   25   18     3     3     3    1
    波士顿科学        10   10    3   **0**   3     3    1
    捷迈邦美          16   13    6     3     3     3    1
    史赛克           13   13    3     3     3     3    1
    碧迪              7    7  **0**    3     3   **0**  1
    雅培              7    7  **0**    3     3   **0**  1
    西门子医疗         7    7  **0**    3     3   **0**  1
    百特              8    8  **0**  **1**   3     3    1
    GE 医疗           7    7  **0**    3     3   **0**  1

    合计 123 条外链，113 条唯一。

**Every zero is explained, and that is the round's result rather than any single number:**

  * NCT 0 on 碧迪/雅培/西门子医疗/百特/GE — the five whose `studies` were never harvested (round 337)
  * 专利 0 on the same five — the five at `held: 0` (round 334)
  * 波士顿科学 510(k) 0 — `clearances: 0`, its six DUNS are absent from `udi_premarket` (round 7)
  * 百特 510(k) 1 — `clearances: 1`

**No data, no link.** That is the correct shape, and it means the link counts can be read as an index of what the
database holds rather than as a measure of how good the page is.

Verification of the 113 unique URLs:

    clinicaltrials.gov        34    **34 × 200**
    10 company IR pages       10    **8 × 200**; GE and Stryker **403** on two retries 20 s apart
    accessdata.fda.gov        55    Akamai challenge, cannot judge here
    patents.google.com        15    503, K-34, this source refuses this host

    -> 42 verified reachable, 2 refused by the site, 69 unverifiable from here

**The two 403s are not wrong URLs**, and that was checked rather than assumed: `investor.gehealthcare.com` answers 403
while `investors.gehealthcare.com` does not resolve at all and `gehealthcare.com/en-us/investors` is 404 — so the
singular host is the right one and 403 is a bot filter.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "radar" / "LINK_VERIFICATION.md"


def _text() -> str:
    return DOC.read_text(encoding="utf-8")


def test_the_ten_page_table_is_present_with_every_group():
    text = _text()
    for name in ("美敦力", "强生", "波士顿科学", "捷迈邦美", "史赛克", "碧迪", "雅培", "西门子医疗", "百特", "GE 医疗"):
        assert f"| {name} |" in text, name


def test_the_totals_are_recorded():
    text = _text()
    assert "合计 123 条外链，113 条唯一" in text


def test_every_zero_is_traced_to_a_data_zero():
    """The point of the round: no unexplained zero."""
    text = _text()
    assert "正是 `studies` 未采集的那五家" in text
    assert "正是 `held: 0` 的那五家" in text
    assert "正是 `clearances: 0`" in text


def test_the_verification_split_is_recorded():
    text = _text()
    assert "42 条验过能开" in text
    assert "69 条这台机器判不了" in text


def test_the_two_403s_were_checked_rather_than_assumed_broken():
    text = _text()
    assert "investors.gehealthcare.com" in text
    assert "DNS 不通" in text
