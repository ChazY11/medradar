"""Sentences this project asserts in prose, and which check - if any - stands behind each.

Why this exists
---------------
A page carries two kinds of claim. One is computed: 「333 条里面 27 条还没查」 is produced by code and re-derived by a check. The
other is written by hand: 「Cardinal Health 有 383,755 台器械、却只有 1 份批文」, 「+89 来自手工批次，账本里没有」. The second kind is
the one that quietly stops being true, because nothing recomputes it - and it is also the kind a reader is most likely to quote.

So each hand-written claim is registered here with the check that covers it, or with the reason it is still hand-written. A claim
whose `covered_by` names a check that does not exist is a finding: it reads as covered and is not.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Claim:
    """One sentence, where it appears, and what stands behind it."""

    id: str
    text: str
    where: str
    covered_by: str
    note: str = ""


CLAIMS: tuple[Claim, ...] = (
    Claim("patent-counts",
          "533 条真实申请人记录 / 179 家受让人（检索命中不算申请人）",
          "/sources、/patents 页面",
          "patent numbers",
          "重算时会排除 assignee_type=query_matched，检索命中不进这个数"),
    Claim("patent-gap-nights",
          "还差 2,467 条 / 321 家，取大的那个（827 家），按每晚 3 家折算约 276 晚（约 9 个月）",
          "/sources 的专利节",
          "patent numbers",
          "round 119 修：此前页面写「每晚 2 家、413 晚、14 个月」，而 round 97 已把夜间改成 3 家；"
          "现在两处都除以同一个常量，并由测试对着脚本断言"),
    Claim("cardinal-distributor",
          "Cardinal Health 有 383,755 台器械，却只有 1 份批文——所以按批文数排序",
          "/sources 的待抓队列",
          "",
          "一次性查询得到的数，没有夜间重跑；写在这里是为了解释排序，不是为了引用"),
    Claim("batch-plus-minus",
          "+89 条来自手工批次，账本里没有记录",
          "/sources 的按晚表",
          "night verdict",
          "账本里 22 次带专利步骤的运行净增全为 0，手工批次另记在 manual_runs.jsonl"),
    Claim("bodyless-four",
          "333 条里面 188 条已降级为摘要、118 条源方本来没有、27 条还没查过",
          "/preprints",
          "preprints numbers",
          "四个数都能从 bodyless.json 与摘要缓存重算"),
    Claim("degraded-source-split",
          "摘要来源：medrxiv 78、biorxiv 75、europepmc 30",
          "/preprints",
          "",
          "与页面同一趟遍历算出，但还没有独立重算的一方——「未覆盖」是实情"),
    Claim("entry-blocked",
          "80 与 443 从站外不通，缺一次控制台放行",
          "/ops 的公网入口块",
          "entry probe",
          "实测记录带观测点与时间，7 天内有效"),
    Claim("maude-exhausted",
          "注册产品码 946 个，待扫 0 个——这张表旧是因为没有东西可写",
          "/ops 的预计算表",
          "night consistency",
          ""),
    Claim("selfcheck-sensitivity",
          "25 项检查都有测试证明它会变红",
          "/ops 的自检表",
          "check sensitivity",
          "只在开发检出上成立；部署机上这一项答「说不了」"),
    Claim("checklist-two-families",
          "这 6 次「数错东西」其实只有两种错：用文本选集合、以及数字的口径不对",
          "docs/radar/CHECKLIST.md",
          "",
          "人工判读 six 条更正得出的归类，没有检查能证实这个二分是穷尽的——下一类出现就该改这张表"),
    Claim("only-green-history",
          "最近 20 次自检里，19 项从未红过",
          "/ops 的自检历史",
          "",
          "这是过去时的事实，不是断言：它描述一段历史，不会再被重算"),
)


def by_id(claim_id: str) -> Claim | None:
    for claim in CLAIMS:
        if claim.id == claim_id:
            return claim
    return None


def uncovered() -> list[Claim]:
    return [claim for claim in CLAIMS if not claim.covered_by]
