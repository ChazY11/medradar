"""The lanes must state the column they searched — and one of them was searching the wrong one.

Measured 2026-12-13 on the production store:

    paper_meta  5,943 rows · paper_id, title, journal, published_at        ← no abstract at all
    trial      12,294 rows · title, lead_sponsor, status, phase, …        ← no summary
    bulk_patent 1,047 rows · patent_id, title, patent_date, patent_type    ← title exists

The patents lane matched the **assignee name only**, so `burst pressure` / `transducer` could never hit: no
term appears in an assignee name. Its title column was one JOIN away. Meanwhile papers and trials genuinely
cannot be widened by code — the text is not collected — so the page has to say that, or a zero there reads
as 「没有这项工作」 instead of 「标题里没有」.
"""

from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
ANSWER = (ROOT / "medradar" / "radar" / "answer.py").read_text(encoding="utf-8")


def test_the_patent_lane_matches_titles_as_well_as_assignees():
    assert "UPPER(p.title) LIKE ?" in ANSWER
    # 计数与取行必须用同一组条件，否则「说有 N 条」而列表只显示申请人命中的那部分
    assert ANSWER.count("UPPER(p.title) LIKE ?") == 2


def test_the_patent_note_says_which_two_columns_it_searched():
    assert "申请人（受让人）与标题" in ANSWER
    # 原有那句必须在：它是「为什么这里 0 常常是覆盖问题」的解释
    assert "检索命中的那批不计入" in ANSWER


def test_the_paper_note_admits_the_state_of_abstract_coverage():
    """第 332 轮起论文线会查摘要，所以措辞分两种，但两种都必须说清 0 的含义：

    * 有摘要 → 给出覆盖率（`摘要覆盖 N/M 篇`），并说明没有摘要的那部分只能按标题命中；
    * 还没补摘要 → 明说「还没有摘要」，并给出 `paper_meta` 的实际列，证明这不是借口。
    """
    assert "摘要覆盖" in ANSWER or "还没有摘要" in ANSWER
    assert "paper_meta 只有 title/journal/published_at" in ANSWER


def test_the_trial_note_admits_there_is_no_summary_column():
    assert "表里没有简要说明列" in ANSWER
