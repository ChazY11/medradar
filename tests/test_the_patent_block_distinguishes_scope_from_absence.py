r"""「This company has no matching row」 and 「this machine has no table」 are different facts.

Round 373. Measured on the live group page 2026-12-06, 雅培:

    专利 说不了：这台机器上没有专利表。

The table is there. ulk_patent_assignee holds **2,260 rows over 980 patents**, and groups._patents returns
{"held": 0, "sample": 980} for that group - the table exists and has no row whose organization matches the
group's name family. Printed as 「没有专利表」, a coverage gap reads as a broken machine, and the next person looks
for a missing table that was never missing.

The block now separates the two: sample > 0 with held == 0 says how many patents the library holds and that none
of their assignees match; sample == 0 keeps the original sentence, because then it is true.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import pages  # noqa: E402


def _text(payload: dict) -> str:
    html = pages._group_patent_block(payload)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_a_populated_table_with_no_match_names_the_scope():
    text = _text({"patents": {"held": 0, "sample": 980, "queries": [], "latest": []}})
    assert "980" in text
    assert "没有一件的受让人" in text
    assert "没有专利表" not in text


def test_an_absent_table_still_says_so():
    text = _text({"patents": {"held": 0, "sample": 0, "queries": [], "latest": []}})
    assert "没有专利表" in text


def test_the_two_messages_are_not_the_same_string():
    with_rows = _text({"patents": {"held": 0, "sample": 980, "queries": [], "latest": []}})
    without = _text({"patents": {"held": 0, "sample": 0, "queries": [], "latest": []}})
    assert with_rows != without
