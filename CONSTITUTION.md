# CONSTITUTION.md — rules that outrank convenience

These are not aspirations. Each one exists because breaking it produced a visible defect on this site.

## 1. Every number is traceable

A number on a page either comes from a query whose source table is named, or it is not printed. A count that could not be read prints `—`
and the page says which table failed and why.

## 2. Rows are not records — say which one you mean

Measured on this deployment:

| table | rows | records | consequence |
| --- | --- | --- | --- |
| `udi_device` | 5,258,159 | 5,258,159 distinct `device_key` (verified: also 5,258,159 distinct DI, so **zero** duplicates) | the headline device count is sound |
| `udi_premarket` | 20,112 | **5,634** distinct submission numbers | calling rows 「批文」 overstated clearances 3.6× |
| `trial` | 2,967 | **2,656** distinct `nct_id` | same study, several search terms |
| `bulk_patent_assignee` | 1,366 | **561** applicant records (the other 805 are search hits) | a search hit is never an applicant record |

Both numbers are printed on `/ops` so the next table that grows a link column is visible before a page quotes it wrong.

## 3. A gap names itself and its reason

「没有」 and 「没查到」 are different claims. Every empty state carries a reason code (`company_not_in_register`,
`patent_bulk_tables_absent`, …) with an action, not just a shrug. A capped harvest says it is capped: the trials line says
「至少在研 200（抓取上限 200，登记库自报 1,679）」, never 「200 个试验」.

## 4. Group-level and identical-name data is labelled

`q=Medtronic` resolves to MEDTRONIC SOFAMOR DANEK, INC. (45,433 devices); MEDTRONIC, INC. (29,841) is a **separate registration**. A page that
silently adds them invents a company. Trials matched at group level say 「集团级匹配」; papers say 「公司级」.

## 5. Degraded content is labelled at the point of use

A paper served at abstract level says 「摘要级（bioRxiv 预印本摘要，非全文）」 and links its real source. Never presented as full text.

## 6. Deleting data is a decision, not a cleanup

The 950 unattributable trials were **not** deleted; they were named and made filterable (`/trials?scope=attributable`, 405 → 286). Silent
deletion loses information the reader cannot recover.

## 7. Reversibility over ambition

Every production change has a rollback: a release directory, a retained `dist.retired-*`, a git revert, a documented restore. Measure before
you change, so the "before" is a number and not a memory.

## 8. The product is one person wide

No microservice, no queue, no orchestration layer that a single maintainer cannot debug at 3 a.m. Complexity must be paid for by a defect it
prevents.
