"""Two misses in #574 have different causes; only one of them is an extraction bug.

Measured on production, 2026-12-12 (round 322), corpus `510k_summary_*.json`:

    K251702  sections: applicant_identity, device_description, intended_use, indications,
              predicate_comparison, biocompatibility, substantial_equivalence, performance_data,
              clinical_data, conclusion
             K231671 IS in the corpus —
               [applicant_identity]      "… 1.3 Predicate Device … K231671 Philips IntelliVue …"
               [substantial_equivalence] "… legally marketed predicate devices ( K231671 ) …"
             neither section was scanned → the page said 「没有可用的前代编号」. FIXABLE.

    K263827  sections: applicant_identity, device_description, predicate_comparison, intended_use,
              sterilization, performance_data, indications
             K262165 appears in **neither** the sections nor the 16,974-character sidecar text.
             → the corpus is missing that page; no extraction rule can find a number that is not there.

So: widen the scan to the two cue-bearing sections (`substantial_equivalence`, `applicant_identity`)
but only accept a K number whose sentence actually carries a predicate cue — otherwise those sections
would drag in sibling clearances and earlier versions, which is the *other* half of #574
(the `K043103` false edge).
"""

from __future__ import annotations

import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar import lineage  # noqa: E402


SE = ("… determination of substantial equivalence of the subject devices with the legally "
      "marketed predicate devices ( K231671 ) . The subject devices are substantially …")
NOISE = "The applicant referenced K043103 and K111111 in earlier filings for other models."


def test_the_substantial_equivalence_sentence_yields_the_predicate():
    rows = lineage.extract(SE, "K251702", "substantial_equivalence", cue_only=True)
    assert [r["predicate_k"] for r in rows] == ["K231671"]
    assert "legally marketed predicate devices" in rows[0]["evidence"]


def test_the_applicant_identity_table_row_yields_the_predicate():
    table = ("1.3 Predicate Device Predicate Device 510(k) No. Company Device Name Product Code "
             "K231671 Philips IntelliVue Patient Monitor MX750")
    rows = lineage.extract(table, "K251702", "applicant_identity", cue_only=True)
    assert [r["predicate_k"] for r in rows] == ["K231671"]


def test_a_number_without_a_predicate_cue_is_not_taken():
    """#574 的另一半就是这条：K043103 在正文里是接口语境，不是前代主张。"""
    assert lineage.extract(NOISE, "K251702", "applicant_identity", cue_only=True) == []


def test_the_strict_sections_are_unchanged():
    """predicate_comparison 里的号码本来就算——那里出现 K 号就是对比表的一部分。"""
    rows = lineage.extract(NOISE, "K251702", "predicate_comparison")
    assert [r["predicate_k"] for r in rows] == ["K043103", "K111111"]


def test_the_builder_scans_the_cue_sections():
    text = (ROOT / "tools" / "build_lineage.py").read_text(encoding="utf-8")
    assert "lineage.CUE_SECTIONS" in text
    assert "cue_only=True" in text


def test_the_cue_sections_are_exactly_the_two_measured_ones():
    assert lineage.CUE_SECTIONS == ("substantial_equivalence", "applicant_identity")
