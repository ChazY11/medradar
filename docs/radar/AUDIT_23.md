# Audit 23 — rounds 30–39 of the second 200

Fourth audit of this segment. AUDIT_20 (1–9), AUDIT_21 (10–19), AUDIT_22 (20–29). This one covers 30–39 and answers the
three questions AUDIT_22 left open.

## 1. The three gaps, measured at round 39

| 条款 | 目标 | 第 29 轮 | 第 39 轮 | 十轮变化 |
| --- | --- | --- | --- | --- |
| (1) 专利申请人记录 / 受让人 | 3,000+ / 500+ | 365 / 129 | **365 / 129** | 0 |
| (2) 论文降级 | 291 篇有路径 | 285（未查 0） | 285 | 0（已满） |
| (3) 稳定入口 | 域名或 443 | 无，20 分钟轮换 | 无，20 分钟轮换 | 0 |

The nightly snapshot has printed 「持平」 beside all eight capability counters for ten nights. **Nothing about these three
changed in rounds 30–39, and rounds 30–39 did not try to change them** — that was audit 22's decision: both remaining
clauses need an operator action, so the rounds went to work that could move. What did change is that the ask is now on the
pages themselves (`/sources` → EPO key, `/ops` → open 80/443), rather than in a status line reading 「还在补」.

## 2. AUDIT_22's three questions

**Q1 — should the patent block say blocked instead of in progress?** Done in round 31: the ask comes first, three concrete
routes, and 「365」不是进度慢，是源头没开. Round 32 did the same for the entry, including the cost of the cheap option
(HTTP without a certificate means the alpha password crosses the network in clear text).

**Q2 — is feature work outrunning correctness work?** Ten rounds produced six defects, and the split is instructive:

| 轮 | 缺陷 | 谁发现的 |
| --- | --- | --- |
| 34 | `"stem" in "system"` — every device called "… System" counted as a joint component | 我读输出 |
| 34 | 一条未分类时整个方向块静默消失 | 我读输出 |
| 35 | 词表与测量脚本两份拷贝，立即漂移（222 vs 184） | 我读输出 |
| 36 | 占比的分母是无日期的全量，而注释写着"有日期的部分" | 我读注释 |
| 40 | 页面上限 50 被当成方向总数（非器械 55 被说成 50） | **人群一致性检查** |
| 40 | 检查器自己的正则被 HTML 标签挡住，报「找不到条数」 | 运行检查器 |

Two of six were found by a machine this time (round 40), against zero in the previous ten. That is the trend worth keeping:
**each round of writing a checker has paid for itself within one or two rounds.**

**Q3 — should the closure scan cover other modules?** Measured rather than guessed: the class needs a module-level factory
that closes over helpers. Counting nested defs across `medradar/radar/*.py` finds exactly **two** such functions —
`pages.py::pages_router` (33 nested) and `api.py::build_router` (40). The other modules have none, so scanning them would
add noise and no coverage. Both are now scanned, and both report 0.

## 3. The defect this audit fixed

**A capped view was labelled with the cap.** `/trials?dir=非器械（药物/疗法）` said 「50 条在研试验」 because 50 is where the
table stopped; the direction actually holds 55. The export held 55, so a reader comparing the page to the file would see
two populations under one label — which is exactly what round 39 fixed for the *filter*, reappearing one level down for
the *cap*.

The page now separates the two: 「55 条在研试验，下表显示前 50 条」. Verified live, and the population check passes for all
three sampled directions.

## 4. The new machine check

`tools/export_audit.py --population 膝关节 …` compares the number a filtered page states with the row count of the scoped
export. It found the capped-view defect on its first run against the live server, and it now guards the whole
「同一个标签下两个人群」 family — the one that produced 176-vs-33 in round 39.

**Its own first version was also wrong**, and said so loudly: the regex stopped at a closing `</b>` and reported
「页面上找不到该方向的条数」 — a parser gap dressed up as a missing fact. Fixed by stripping tags before matching, which is
the same lesson as round 23's truncated catalogue parser: the checker needs checking too.

## 5. What the next audit should ask

1. Three audits have now each found the truncated-view defect in a new place (window→total at 17, cap→total at 40,
   filter→population at 39). Is there a *systematic* place where slicing happens that no check covers yet — CSV row caps,
   `/download` limits, the nightly's `KEEP_ENTRIES`?
2. The population check depends on a page string (`只看方向：… N 条`). That is a brittle contract: a copy edit breaks the
   check silently into "unknown". Should the page emit a machine-readable count (a `<meta>` or a JSON endpoint) instead of
   having the checker parse prose?
3. Ten rounds, six defects, two found by machines. If the ratio keeps improving, is there anything left worth building
   against clause (1) and (3) without the operator?
