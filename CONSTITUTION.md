# CONSTITUTION.md — rules that outrank convenience

These are not aspirations. Each one exists because breaking it produced a visible defect on this site.
Every rule cites that defect in a `Source:` line, so `wkf bind` can refuse a rule that protects
nothing anyone can point at. Add the source before the rule, always.

## 1. Every number is traceable

A number on a page either comes from a query whose source table is named, or it is not printed. A count that could not be read prints `—`
and the page says which table failed and why.

**Source:** K-10 — `/preprints` and `audit_evidence` disagreed about the same 345 rows (333/18/0/12 on the page vs 215/9/118/12 in the tool)
until both were made to read one query. A number that two surfaces compute differently is not traceable.

## 2. Rows are not records — say which one you mean

Measured on this deployment:

| table | rows | records | consequence |
| --- | --- | --- | --- |
| `udi_device` | 5,258,159 | 5,258,159 distinct `device_key` (verified: also 5,258,159 distinct DI, so **zero** duplicates) | the headline device count is sound |
| `udi_premarket` | 20,112 | **5,634** distinct submission numbers | calling rows 「批文」 overstated clearances 3.6× |
| `trial` | 2,967 | **2,656** distinct `nct_id` | same study, several search terms |
| `bulk_patent_assignee` | 1,366 | **561** applicant records (the other 805 are search hits) | a search hit is never an applicant record |

Both numbers are printed on `/ops` so the next table that grows a link column is visible before a page quotes it wrong.

**Source:** K-4 — 2,656 is the distinct `nct_id` count against 2,967 rows; the same table-level distinction is what makes
`udi_premarket`'s 20,112 rows stop being 5,634 clearances.

## 3. A gap names itself and its reason

「没有」 and 「没查到」 are different claims. Every empty state carries a reason code (`company_not_in_register`,
`patent_bulk_tables_absent`, …) with an action, not just a shrug. A capped harvest says it is capped: the trials line says
「至少在研 200（抓取上限 200，登记库自报 1,679）」, never 「200 个试验」.

**Source:** K-3 — patent coverage is 561 applicant records / 181 assignees against a 3,000 / 500 target, and the rule is that
`/sources` reports that cause instead of the number quietly being absent.

## 4. Group-level and identical-name data is labelled

`q=Medtronic` resolves to MEDTRONIC SOFAMOR DANEK, INC. (45,433 devices); MEDTRONIC, INC. (29,841) is a **separate registration**. A page that
silently adds them invents a company. Trials matched at group level say 「集团级匹配」; papers say 「公司级」.

**Source:** K-4 (950 of 2,656 trials matched only by a generic term: `COLLEGE`, `SMITH`, `SPINAL`) and
`docs/radar/AUDIT_08.md`, where the tool denied owning a company it holds 45,433 devices for.

## 5. Degraded content is labelled at the point of use

A paper served at abstract level says 「摘要级（bioRxiv 预印本摘要，非全文）」 and links its real source. Never presented as full text.

**Source:** K-10 — 118 open-full-text excerpts were being counted as author abstracts until the page split the two and stopped
re-counting the excerpts as unlooked-at.

## 6. Deleting data is a decision, not a cleanup

The 950 unattributable trials were **not** deleted; they were named and made filterable (`/trials?scope=attributable`, 405 → 286). Silent
deletion loses information the reader cannot recover.

**Source:** `DECISIONS.md`, entry "2026-12-02 — Trials may not be deleted for being unattributable", whose rejected alternative was
deleting 36 % of the corpus without telling the reader.

## 7. Reversibility over ambition

Every production change has a rollback: a release directory, a retained `dist.retired-*`, a git revert, a documented restore. Measure before
you change, so the "before" is a number and not a memory.

**Source:** K-12 — the 2.9 GB reference store had no current backup, only a Dec 2 `.bak180` and a Nov 23 `.gz`; and K-18 — a `systemctl
restart` with an export in flight hung for 76 s because a stop had no ceiling (`TimeoutStopSec=20` brought it to 3 s).

## 8. The product is one person wide

No microservice, no queue, no orchestration layer that a single maintainer cannot debug at 3 a.m. Complexity must be paid for by a defect it
prevents.

**Source:** K-1 — two stalls in one day, both recovered only by a restart, because a long synchronous build inside a request is an outage on
a one-worker box; the `/api/meta` 503 decision in `DECISIONS.md` is the correction, not a longer timeout.
