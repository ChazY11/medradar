# Audit 18 — rounds 170–179

Eighteenth audit. The ten rounds before it ran one question — **does a number tell the reader what it is?** — and
the failures came in a queue (comma-split names, prefix-to-one-entity, exact-name-many-DUNS, coverage denominators,
exports that dropped the page's caveat, a hard-coded "92 家"). This audit asked the mechanical form:

> which numbers on this site are **written down**, and which are **read** — and do they agree?

## 1. The finding

`/sources` printed **two different answers to one question, on one page**:

```
专利只覆盖了部分受让人 —— 92 个受让人有专利数据
专利线：库里 394 条专利，归属到 129 个受让人
```

92 was a **materialised counter**, written by the nightly at 2026-11-28 20:47. 129 was a live `COUNT`. Round 178's
patent run moved the true value the moment the counter was written, and the page kept reporting both.

`coverage()` prefers materialised counts on purpose — reading `register_codes` live costs 6.7 s because it expands
the JSON product codes of 5.2 M rows, and the page took 21.5 s before the materialisation. That trade is right. What
was wrong is that a *second*, cheap live count printed the same fact as a different number beside it.

**Fix:** the lane's live count wins for `patent_assignees`, because it is one indexed `COUNT`. Stated in the code:
「the page may not state two answers to one question」.

## 2. The seam that caused it, and one more instance

The audit's real subject is the seam between materialised and live, not the number 92. Two more items sat on it:

- `图谱只覆盖 3 家公司 —— 科技地图追踪 Philips / GE / Dräger` was **hard-coded text**. Adding a fourth company
  would have left the sentence saying three. Now read from the snapshot, so it says 3 today by measurement.
- Failure counts against `product_code_class` (5,181) versus the reachable set (946): fixed in round 171 after my
  own sentence got it backwards — recorded here because it is the same seam.

## 3. How the map gap line broke twice while I fixed it

Worth writing down, because both failures were **silent**:

1. `companies` is keyed by id in my first reading → iterating it yielded strings → `AttributeError` → swallowed by
   `except` → the gap line vanished. The page did not error; a true statement simply disappeared.
2. `companies` is in fact a **list of id strings** (`["draeger", "ge", "philips"]`) and the display names live on
   the topic rows. Filtering for dicts gave an empty list, again silently.

Only checking the deployed page for the sentence found this. A unit test that fed the shape I *assumed* passed both
times. The test now covers both shapes plus the string-list-with-names-in-topics case.

## 4. What still reads from the frozen counter

`failure_codes`, `failure_models`, `failure_brands`, `trial_sponsors`, `specialties`, `register_codes` are all
materialised and up to a day stale. None of them is currently contradicted by another number on the same page, so
none was changed this round. The rule to hold: **when a page gains a live count of something it already shows from
the cache, the live one must replace it, not sit beside it.**

## 5. What the next audit should ask

1. Every `.get(<key>) or 0` on a materialised dict: is a zero there "measured zero" or "not written yet"?
2. `/sources` numbers that appear in `gaps` text as literals inside f-strings (`555 次`, `2248 次`) — are they read
   from the ledger at render time, or captured when the string was written?
3. The 21.5 s → materialised trade: has anything else been materialised since that made a number stale in the same
   way, on a page that also computes it live?
