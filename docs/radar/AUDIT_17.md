# Audit 17 — rounds 160–169

Seventeenth audit. The previous ten rounds ran one question: **a name resolves to an entity, and the page's
numbers belong to that entity — does the page say so?** Three cases turned up in sequence (166, 168, 169), each
hidden behind the one before it. This audit asks the general form of that question:

> which numbers on this site are a **subset presented as the whole**?

## 1. The measurement that answers it

```
failure index product codes swept        838
product codes the register knows       5,181
coverage                                16.2%

MEDTRONIC* codes                        403
of those swept                          188   (47%)
```

Every failure count on the site — the device card, the company total, the field table — is a count **inside that
window**. The company page printed `53,128 失效记录` for Medtronic with no mention that roughly half of that
company's product codes had never been swept. A reader takes it as "Medtronic has 53,128 failure reports"; the
truth is "we found 53,128 in the part of the register we have swept".

Fixed on both pages, from one function:

```
失效记录只覆盖已扫过的 838 / 5,181 个产品码（16%）。没扫到的码下没有记录，不代表没有人上报——
MAUDE 是自愿上报，我们的索引按报告文件逐个产品码扫。
```

Four states kept distinct: covered / unknown denominator (`比例未知`) / index empty (`还是空的`, i.e. no counts, not
no reports) / index unreadable (with the error).

## 2. What the last ten rounds found, in the order they hid each other

```
166  a company name with a comma split into two companies; "L.P." resolved as someone else
168  a prefix ("Medtronic") resolved to one legal entity; five others unmentioned, totals read as the group's
169  an EXACT name ("MEDTRONIC, INC.") is seven DUNS in this register; the page showed the largest silently
```

Each was found by using the page, not by reading it. Each fix exposed the next: 166's note led to comparing
entities, 168's note led to checking whether exact matches are single entities, 169's note asked whether any count
covers what it claims.

## 3. Same question, other numbers, still unanswered

| number | is it a subset? | stated? |
| --- | --- | --- |
| failure counts | yes — 16% of codes | **yes, this round** |
| patents (264 / 92 assignees) | yes | yes,「未收录」+ bounds |
| papers | yes — archived full texts only | yes, on every page that shows them |
| trials | company or group level | yes,「集团级」label |
| devices | full register | n/a |
| `code_leader` / 同类规模 | devices with a linked 510(k) only | yes, in the block |
| **`/map` snapshot** | one crawl, refreshed nightly | yes, age + 已过期 |
| **`/radar` "近 14 天"** | our corpus | yes |

So the failure lane was the last unqualified subset. It is now qualified.

## 4. Not fixed

- **`/area` failure block** states the report-date window but not the code coverage. The sentence exists; wiring it
  there is a one-line follow-up, and it is not claimed as done.
- **`code_leader` older than the failure index**: leaders are built from `udi_premarket`, the failure counts from
  swept codes; two different windows in one table, each labelled separately but not compared on the page.
- Standing gaps unchanged: patents 92 assignees; `paper_field` 2,414 / 5,560; nine of twenty fields unrankable;
  285 bodyless corpus records.

## 5. What the next audit should ask

1. Take every number on `/sources` and ask the same question: subset or whole, and does the page say which?
2. The two windows in `code_leader` vs the failure index — measure how far apart they are before deciding whether
   the page can say anything useful about it.
3. `/area`'s failure block: wire the coverage sentence and check the page still reads.
