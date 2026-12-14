"""R29: /trials 状态分布给 ClinicalTrials 裸枚举中文标签（原代码保留）.

2026-12-14 生产 /trials：「状态分布：COMPLETED 7,793、TERMINATED 1,298、…」。
现在是「已完成（COMPLETED） 7,793、已终止（TERMINATED） 1,298 …」——标签在前、原代码保留
（导出与 API 用同一个代码）。
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar.pages import TRIAL_STATUS_ZH  # noqa: E402


def test_the_common_trial_statuses_have_a_chinese_label():
    assert TRIAL_STATUS_ZH["COMPLETED"] == "已完成"
    assert TRIAL_STATUS_ZH["TERMINATED"] == "已终止"
    assert TRIAL_STATUS_ZH["RECRUITING"] == "招募中"
    assert TRIAL_STATUS_ZH["ACTIVE_NOT_RECRUITING"] == "进行中（不再招募）"


def test_the_raw_code_stays_the_key():
    for code in ("RECRUITING", "ACTIVE_NOT_RECRUITING", "NOT_YET_RECRUITING",
                 "ENROLLING_BY_INVITATION", "COMPLETED", "TERMINATED", "WITHDRAWN",
                 "SUSPENDED", "UNKNOWN"):
        assert code in TRIAL_STATUS_ZH
