# Audit 24 — rounds 40–49 of the second 200

Fifth audit of this segment. AUDIT_20 (1–9), 21 (10–19), 22 (20–29), 23 (30–39).

## 1. The three gaps, measured at round 49

| 条款 | 目标 | 第 39 轮 | 第 49 轮 | 十轮变化 |
| --- | --- | --- | --- | --- |
| (1) 专利 | 3,000+ 申请人记录 / 500+ 受让人 | 365 / 129 | **971 条专利-受让人记录 / 394 件专利** | 0（源头未开） |
| (2) 论文降级 | 291 篇有路径 | 285（未查 0） | 285 | 0（已满） |
| (3) 稳定入口 | 域名或 443 | 无，20 分钟轮换 | 无，20 分钟轮换 | 0 |

Round 49's numbers come from `bulk_patent_assignee` (971) and `bulk_patent` (394) — the first time this audit has quoted the
table names rather than the page's labels, so the gap between "365 条申请人记录" and "971 条专利-受让人记录" is now visible:
they are different counts of different things, and both are far from 3,000.

**No round in 40–49 attempted (1) or (3), by design** (AUDIT_22's decision). What did change: both asks now sit on the pages
(`/sources`, `/ops`) as concrete operator actions with costs stated, and the tunnel measurement (median 18.8 min) is the
evidence behind the ask rather than a footnote.

## 2. AUDIT_23's three questions

**Q1 — where else does slicing happen silently?** Rounds 41–44 answered it by finding three more instances, all in exports:

| 轮 | 截断 | 说清了吗 |
| --- | --- | --- |
| 40 | 页面上限 50 当成方向总数（55→50） | 现在「55 条，下表显示前 50 条」 |
| 41 | 品牌 40/50 两套上限，且真截断在上游 `LIMIT 12` | 两处都陈述，用登记表总数 |
| 42 | `paper_terms(limit=120)` 而索引有 1,280 | 三格式都写「只列前 120 个（共 1280）」 |
| 44 | 论文页 10 个显著词 vs 导出 120 个原始词 | 两个人群分开命名 |

**Q2 — should the page emit machine-readable counts?** Done (round 43–45): `<meta>` + `X-Medradar-*` headers, checker
reads two integers. The brittleness it removed was real: the previous version parsed 「只看方向：… N 条」 out of prose.

**Q3 — is time still well spent on (1) and (3)?** Nothing in these ten rounds changed the answer: both need an operator
action. They are now the only two items in the goal that cannot move, and they are stated as such on the pages.

## 3. The defect this audit fixed

**A wrong invocation could pass as an honest 「说不了」.** Round 49 introduced exit 2 for "cannot say"; argparse also exits 2
when it does not understand its arguments. So a self-check wired with the wrong flag would be classified `unknown` — the
line would print 「说不了，不是过了」 and the check would look thoughtful while doing nothing.

Measured: `stall_audit.py --bogus` → 2, `stall_audit.py` on an empty ledger → also 2. Now "cannot say" is **3**, and 2 stays
what argparse means. The test pins both numbers and asserts they differ.

This is the same shape as every other defect in this segment: **a distinction that existed in prose and not in the exit
code.** The word 「说不了」 was right; the mechanism could not tell it from 「你调错了」.

## 4. What the ten rounds produced, by kind

| 轮 | 类型 | 结果 |
| --- | --- | --- |
| 40 | 审计 + 新检查器 | population match 上线，当场抓到 50-vs-55 |
| 41 | 修复 | 品牌两层上限，上游 `LIMIT 12` 首次被写出来 |
| 42 | 修复 | 论文 120/1280；账本裁剪改为累计标记 |
| 43 | 契约 | `<meta>` + 响应头；同时炸出 latin-1 500 |
| 44 | 契约扩展 | 公司与论文两条线，抓到两处同名不同人群 |
| 45 | 工具 | 样本自数据选取（8,475 品牌的案例） |
| 46–47 | 能力 | 账本记计数，`/ops` 与 `/sources` 显示增量 |
| 48–49 | 能力 + 检查 | 停顿判定，第三态 `unknown` |

Six of the ten rounds produced a machine check or extended one. That is the trend AUDIT_23 identified and it held.

## 5. What the next audit should ask

1. **The third state is used by one check only.** Do the other eleven distinguish "read nothing" from "found nothing"? The
   store probe does (`-1` vs `0`), but `gap_audit` and the export audit report `unknown` as a string inside a finding list,
   not as a status. Worth unifying.
2. **`/sources` and `/ops` both read the same ledger independently.** Two renderers of one file can drift the way the bucket
   list did in round 35. Is there a shared summary module, or two?
3. **Clause (1) has a partial path nobody has tried**: `bulk_patent` holds 394 rows already. Could the page say how many
   *distinct assignees* those 394 name, and what the 3,000 target would require? A number the operator can act on beats a
   target they cannot.
