# Audit 21 — rounds 10–19 of the second 200

Second audit of this segment. Rounds 1–9 were measured in AUDIT_20. These ten rounds went after the three hard gaps and
then kept finding defects in the machinery underneath them. This audit answers one question: **which of the three looks
closed and is not?**

## 1. The three gaps, as they actually stand (measured 2026-11-30)

| 条款 | 目标 | 现在 | 判定 |
| --- | --- | --- | --- |
| (1) 专利 | 3,000+ 申请人记录 / 500+ 受让人 | **365 / 129** | **19 轮零增长** |
| (2) 论文降级 | 291 篇有降级路径 | **167 有摘要 + 118 源方确认无摘要 = 285，未查 0** | 在可达范围内**完成** |
| (3) 稳定入口 | 自有域名或 443 | 仍用免费中转，**地址每 20 分钟换一次** | **零落地** |

### (2) is genuinely closed, and here is why that is not self-congratulation

The last observation in round 13 said "167 有摘要 · 30 源方无摘要 · 88 未查". Ten rounds later the cache holds 285
records: **167 with an abstract and 118 with a verified absence at the source**, no record left in "not looked at". The
distinction matters more than the count: 118 of those are records the source cannot give text for, and the page says
「源方没有摘要（查过，不是我们没取到）」 rather than leaving them looking like our failure. That was AUDIT_20's finding
and it is now carried through every surface — page, CSV, JSON, Markdown.

### (1) has not moved by one record, and no round in this segment could have moved it

Twenty rounds of effort on clause (1) produced: eight patent sources probed and found unusable, per-company refusal
records with HTTP status, 75 self-matched rows deleted, and a substitute lane built. **The applicant count is still 365.**
Every path to growth runs through one of: an EPO OPS key, a resolved DNS name, or a host that google patents does not
refuse. None of those is a code change, and pretending otherwise would be the dishonesty this project is built against.

The substitute lane is not a substitute for the number: 510(k) lineage describes regulatory continuity, not invention.
It is genuinely useful (25,580 filings claiming a predecessor, 31,468 resolvable edges) and it is *not* patent coverage.

### (3) is gated on one click or one token, and this segment only learned how bad the status quo is

The measured facts now on record: 443 is not blocked on the host (INPUT policy ACCEPT, the iptables chain only rejects
specific IPs on port 22); the console firewall is the gate; the free relay expires sessions every 20 minutes, so **the
current address cannot be shared with anyone**. That is a better-understood zero, not progress toward one.

## 2. The defect this audit fixed

**The one capability this segment built could not be found.** `/lineage` existed since round 15, reachable only from the
top nav and its own form. A reader looking at a device — the place a K number actually appears — saw nothing about its
lineage. A capability nobody can find is not a capability, and this one is the substitute lane for the thing a missing
key blocks.

Now every clearance card carries one line:

```
血缘：声称前代 1 个：K182600；有 1 份批文把它当作前代。看它的链路
（申请人对 FDA 的等同性主张，不等于所有权）。
```

Three states, and the empty one is stated rather than omitted: 「这份批文没有声称前代，也没有别的批文声称它是前代。」

## 3. Machinery defects fixed in these ten rounds (all the same shape)

Rounds 10–19 fixed eight defects, and every one was the same shape: **a status about our own plumbing used to explain a
fact about the data or the deployment.**

| 轮 | 缺陷 | 错的"原因" |
| --- | --- | --- |
| 10 | 118 条无摘要归因于抓取失败 | 源方本来就没有摘要 |
| 11 | `/preprints` 只印机器码 | 含义在导出里，页面上没有 |
| 12 | 部署重启被判成宕机 | 重启中，不是故障 |
| 13 | 第 9 轮重复的专利探针 | 台账里明明有重试组 |
| 14 | 75 条检索命中是自命中 | 自己命中自己不算证据 |
| 16 | 生成的产物只生成一次 | "语料是这样" vs "上次看时是这样" |
| 17 | 20 步的窗口被说成"共 20 步"；计数也来自窗口 | 截断当成了全部 |
| 18 | quiet.jsonl 找错目录，还怪服务没配 | 变量没定义，怪到了设置上 |

Two of them (12 and 18) pointed at **the wrong repair**. That is the cost of a wrong reason: it is worse than no reason.

## 4. What the next audit should ask

1. Clause (1) cannot move from code. Is the honest move to **stop spending rounds on it** and say so on the page — i.e.
   relabel the patent block from "还在补" to "卡在源头，需要一次运营动作"?
2. Clause (3) likewise. Two of three clauses are operator-gated; a segment that keeps "making progress" on them without
   touching them is measuring, not delivering.
3. Is there a third substitute that *is* code-only and *is* about invention — e.g. ClinicalTrials.gov device trials
   (2,967 rows) tied to sponsors, which shows who is developing what right now?
