r"""A group and a single legal entity are not two numbers of the same kind.

Round 332, closing what round 331 opened. The deployed `/compare?q=Medtronic,Abbott` printed:

    在这 6 个指标 上，美敦力（14 个法人）领先 5 项，ABBOTT 领先 1 项；
    差距最大的是 注册设备：美敦力（14 个法人）98,258 对 14（7018.4 倍）

**That 7,018 was the ratio between a whole group and one row of the register.** With round 331's resolver fix all
ten names resolve to their groups, so a mixed pair cannot arise from a group name any more - but a reader can still
type a legal entity beside a group name, and the page must not score it.

Every column now carries `level` (`group` or `entity`) from the route, and `_compare_verdict` refuses to rank when
the set has more than one value:

    这一屏不评胜负：美敦力（14 个法人）是整个集团（它名下所有法人的合计），ABBOTT 只是注册表里的一行。
    两者的倍数差是口径差，不是规模差——把集团和单个法人并排比较，得到的任何比值都没有意义。
    要同口径对比，请两边都用集团名（美敦力），或两边都用你在／公司页看到的同一个法人。

**A refusal with a reason, not an empty section.** The table below still prints both columns, so a reader can see
what each one counted - which is the difference between declining to answer and hiding the question.

Same-level columns still score normally: `美敦力 98,258 对 雅培 4,471（22.0 倍）` is a real comparison and the
page makes it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import _compare_verdict  # noqa: E402

PAGES = ROOT / "medradar" / "radar" / "pages.py"
METRICS = [("注册设备", "devices"), ("在研试验", "trials")]

MIXED = [
    {"found": True, "company_name": "美敦力（14 个法人）", "level": "group", "query": "美敦力",
     "devices": 98258, "trials": 1682},
    {"found": True, "company_name": "ABBOTT", "level": "entity", "query": "Abbott",
     "devices": 14, "trials": 5},
]

SAME = [
    {"found": True, "company_name": "美敦力（14 个法人）", "level": "group", "query": "美敦力",
     "devices": 98258, "trials": 1682},
    {"found": True, "company_name": "雅培（14 个法人）", "level": "group", "query": "雅培",
     "devices": 4471, "trials": 0},
]


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_a_mixed_pair_is_not_scored():
    text = _plain(_compare_verdict(MIXED, METRICS))
    assert "不评胜负" in text
    assert "领先" not in text, text


def test_the_refusal_names_both_bases():
    text = _plain(_compare_verdict(MIXED, METRICS))
    assert "整个集团" in text
    assert "注册表里的一行" in text


def test_the_refusal_says_the_ratio_is_about_scope_not_size():
    text = _plain(_compare_verdict(MIXED, METRICS))
    assert "口径差" in text
    assert "不是规模差" in text


def test_the_refusal_offers_the_way_to_compare_properly():
    text = _plain(_compare_verdict(MIXED, METRICS))
    assert "两边都用集团名" in text


def test_same_level_still_scores():
    text = _plain(_compare_verdict(SAME, METRICS))
    assert "领先" in text
    assert "不评胜负" not in text


def test_the_route_tags_every_column():
    source = PAGES.read_text(encoding="utf-8")
    assert '"level": "group"' in source
    assert 'data[-1]["level"] = "entity"' in source


def test_the_measurement_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "7018.4" in source or "7,018" in source
    assert "not two numbers of the same kind" in source
