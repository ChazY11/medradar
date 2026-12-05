"""Which of the ten stand on the same FDA product code - and what that does not mean.

Round 308, on the brief's third point. Measured against the production store 2026-12-05:

    group        DUNS  product codes        pair                    shared
    美敦力         22        511             捷迈邦美 × 史赛克           176
    碧迪           20        497             雅培 × 西门子医疗           164
    史赛克         14        370             美敦力 × 史赛克             157
    捷迈邦美        19        362             美敦力 × 强生               150
    西门子医疗       9        343             强生 × 史赛克               147
    强生           23        285
    雅培           18        281             279 codes carry 3+ groups
    波士顿科学        6        220
    GE 医疗        25        119             LLZ   8 groups
    百特           12         77             GCJ   8 groups

Ten groups in **2.6 s**, from `udi_device.product_codes` (a JSON array) joined to each group's DUNS set. Note
`udi_premarket` has **no product-code column** - clearances carry only `labeler_duns`, so this network is counted
on device registrations rather than approvals.

**The caveat is the reason this file exists.** 「8 家共处 LLZ」 is not 「八方竞争」:

    LLZ = System, Image Processing, Radiological     radiology, class 2
    GCJ = Laparoscope, General & Plastic Surgery     gastroenterology/urology, class 2
    FOX = Stand, Infusion                            general hospital, class 1
    OUG = Medical Device Data System                 general hospital, class 1

A regulatory category, not a market. Measured: the firms with the most devices under LLZ are MAZOR ROBOTICS
(532), BIOMET MICROFIXATION (297) and Riverain Technologies (253) - **the ten groups appear with a handful each**.
Under GCJ it is ELMED (4,856) and Surgical Direct (2,365).

So a shared-code count measures **breadth** - how many regulatory categories a group reaches into - and nothing
about who is winning in one. A code shared 1-device-to-5,000 and one shared 200-to-180 count the same, which is
the measure's largest distortion and is stated on the page rather than hidden.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "docs"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from medradar.radar.groups_chart import overlap  # noqa: E402

DOC = ROOT / "docs" / "radar" / "OVERLAP_NETWORK.md"

CODES = {
    "A": ["X", "Y", "Z", "W"],
    "B": ["X", "Y", "Q"],
    "C": ["X", "Z"],
    "D": [],
}


def test_the_matrix_is_symmetric():
    result = overlap(CODES)
    for left in result["labels"]:
        for right in result["labels"]:
            assert result["matrix"][left][right] == result["matrix"][right][left]


def test_the_diagonal_is_the_groups_own_count():
    result = overlap(CODES)
    assert result["matrix"]["A"]["A"] == 4
    assert result["codes_total"]["A"] == 4


def test_a_pair_counts_the_intersection():
    matrix = overlap(CODES)["matrix"]
    assert matrix["A"]["B"] == 2
    assert matrix["B"]["C"] == 1


def test_a_group_with_no_codes_is_left_out():
    """A zero row would read as 「shares nothing」 rather than 「we found nothing to count」."""
    assert "D" not in overlap(CODES)["labels"]


def test_multi_party_needs_three_or_more():
    result = overlap(CODES)
    assert result["multi_party_total"] == 1
    assert result["multi_party"][0]["code"] == "X"
    assert result["multi_party"][0]["groups"] == ["A", "B", "C"]


def test_duplicate_codes_inside_one_group_count_once():
    result = overlap({"A": ["X", "X", "Y"], "B": ["X"]})
    assert result["codes_total"]["A"] == 2
    assert result["matrix"]["A"]["B"] == 1


def test_the_document_carries_the_measured_numbers():
    text = DOC.read_text(encoding="utf-8")
    assert "176" in text and "279" in text
    assert "2.6 秒" in text or "2.6" in text


def test_the_document_says_the_premarket_table_has_no_product_code():
    """A reader who assumes clearances carry codes will count the wrong thing."""
    text = DOC.read_text(encoding="utf-8")
    assert "`udi_premarket` 没有产品码列" in text


def test_the_document_refuses_the_competition_reading():
    text = DOC.read_text(encoding="utf-8")
    assert "不等于「八方竞争」" in text
    assert "监管分类，不是竞争赛道" in text


def test_the_document_names_who_actually_holds_the_widest_code():
    """The evidence for the caveat, not just the caveat."""
    text = DOC.read_text(encoding="utf-8")
    assert "MAZOR ROBOTICS" in text
    assert "532" in text


def test_the_document_states_the_measures_largest_distortion():
    text = DOC.read_text(encoding="utf-8")
    assert "最大的失真处" in text
