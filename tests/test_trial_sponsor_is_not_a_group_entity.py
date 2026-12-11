"""「集团其它法人」这个说法对多数申报人不成立。

第 286 轮实测（BOSTON SCIENTIFIC，query_key 下 855 条）：
`本法人 538 · 其它 317`——数字与页面完全一致（62.9% 也对），
但那 317 条里 **200 条的申报人是医院/大学**（Aarhus University Hospital、Albany Medical College…），
还有个人研究者（Alfonso Fasano、Ashwin Viswanathan）与学会。
它们不是「集团的其它法人」，是**检索命中的别的申报人**。
"""

from __future__ import annotations

from medradar.radar.trials import _ACADEMIC_SPONSOR


def test_a_hospital_counts_as_academic():
    assert _ACADEMIC_SPONSOR.search("Aarhus University Hospital")
    assert _ACADEMIC_SPONSOR.search("Albany Medical College")
    assert _ACADEMIC_SPONSOR.search("A.O. Ospedale Papa Giovanni XXIII")
    assert _ACADEMIC_SPONSOR.search("Barts & The London NHS Trust")


def test_a_subsidiary_is_not_academic():
    assert not _ACADEMIC_SPONSOR.search("Boston Scientific Japan K.K.")
    assert not _ACADEMIC_SPONSOR.search("Medtronic Vascular")


def test_an_individual_investigator_is_not_academic_either():
    # 个人研究者既不是医院也不是集团法人——页面必须说「其它申报人」，不能用「集团其它法人」盖住。
    assert not _ACADEMIC_SPONSOR.search("Alfonso Fasano")