# Audit 20 — rounds 1–9 of the second 200

First audit of this segment. The nine rounds before it were spent turning the three hard gaps into measured facts:
patent sources probed one by one, the block downgraded to abstracts, the four access paths measured. This audit asked
what those rounds had actually settled - and found that one of them had settled the wrong thing.

## 1. What the audit found

**The paper-downgrade work attributed 118 records to our own failure when the cause is the source.**

`/preprints` showed, for a record with no abstract: 「没有摘要，原因见状态列」, where the status column reads `failed` or
`empty_record`. Both of those describe **our fetch**, not the source. So a reader concluded: our crawler failed, try
again later. Measured, on three of the 118:

```
PMC10566792   Europe PMC 命中（PMC）  abstractText 0 字符
PMC11834729   Europe PMC 命中（MED）  abstractText 0 字符
PMC12233106   Europe PMC 命中（MED）  abstractText 0 字符
```

Europe PMC has the record and the abstract is **empty at the source**. Nothing we retry will change it. That is a
different fact from a fetch failure, and it was the one fact the page could not state.

## 2. What was fixed

Three states, told apart, in the cache and on the page:

| 状态 | 含义 | 页面措辞 |
| --- | --- | --- |
| 有摘要 | 降级成功 | 读摘要（N 字符）+ 摘要级 + 不是全文 |
| 源方无摘要 | 查过，源方没有 | 源方没有摘要：Europe PMC 记录存在，但 abstractText 为空（日期 查过） |
| 还没查 | 我们没查 | 还没有查过摘要 |

Live, on the first page of /preprints:

```
其中 19 条已经降级为摘要（作者摘要，不是全文）；20 条源方本来就没有摘要（查过，不是我们没取到）；11 条还没有查过。
```

`lookup()` deliberately still returns `None` for a negative entry: every caller that asks "is there text to show" must
keep getting nothing, or an empty box would render as if it held a summary.

## 3. The honest state of clause (2)

Clause (2) says 291 records should get a downgrade path. As of this audit:

```
有摘要      167 / 285  (58%)
源方无摘要    20 / 285  查过，源方确实没有
未查         98 / 285  夜间每次补 40 条，三夜内查完
```

So the truthful statement is **not** "291 篇拿到了降级路径". It is: **167 有摘要，其余将在查完后归入"源方无摘要"**,
and that second group will never have text - the source has none. The page says both.

## 4. A performance fact worth recording

Europe PMC answers **urllib in ~20 s per request** while `curl` takes 0.6 s from the same host (measured 2026-11-30,
two runs each, IPv4 forced and not). That is why a 118-record pass could not finish inside one command: it is not our
code, and the fix was to bound the work (40 a night) rather than to wait longer. A future round could try a persistent
connection; this audit did not, and does not claim to have.

Also found: the first backfill run was killed by the caller's timeout and **lost every answer**, because the cache was
written only at the end. It now saves every 10 records.

## 5. What the next audit should ask

1. Clause (1): patents have recorded failures nightly since round 9 and coverage has not moved by one record. The audit
   can find defects; it cannot conjure a source. Is there a second-best path - e.g. the 1,046 existing assignee rows
   re-examined for false `query_matched` classifications, or the FDA-side data (510(k) summaries) mined for R&D signals?
2. Clause (3): zero progress, entirely gated on an operator action. Three of the four paths need a credential; the
   console toggle needs a click. Is there a way to make the current free relay *look* stable (pinned subdomain, or a
   URL that redirects to the current one)?
3. Are there other places where a status about **our** behaviour is used to explain a fact about **the data**? That is
   the exact defect this audit fixed, and it is a shape, not an instance.
