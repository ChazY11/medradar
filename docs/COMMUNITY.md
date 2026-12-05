# Community

Where to go, what is open, and what a contribution has to survive.

This file is the in-repo mirror of
[Discussions](https://github.com/ChazY11/medradar/discussions). The Discussions are where
conversation happens; this page is the map, kept in version control so it can be reviewed like
anything else.

---

## Routing: which door

| You want to | Go to |
| --- | --- |
| Start here, understand the project | [`README.md`](../README.md) → **Limitations** first, then **Roadmap** |
| Small, verifiable contribution (~an hour) | [`GOOD_FIRST_ISSUES.md`](GOOD_FIRST_ISSUES.md) — eight of them |
| Contribute **without writing code** | the curated dictionaries: `config/companies_*.json`, `config/tracks_*.json`, `config/product_catalog_zh.json` — the highest-value work in the repo |
| Propose or argue about a **public data feed** | Discussions → **Ideas**, using the pinned proposal template |
| "How do I run this / why is this number X" | Discussions → **Q&A** (answerable — mark the answer) |
| Claim a large issue, discuss a plan | the issue itself, or **Q&A** |
| Show something built on the data | Discussions → **Show and tell** |
| Report a **wrong published number** | open a `data_correction` issue, not a discussion — a number needs a permalink and a permanent record |
| Report a dead end you walked to the end | Discussions → **Show and tell**, in the negative-results thread |

## What is open right now

Six large data-source problems, each with a design brief, explicit non-goals and a
definition of done that contains numbers:

| Issue | Size | Why it is hard |
| --- | --- | --- |
| [#182](https://github.com/ChazY11/medradar/issues/182) — `RegionAdapter` seam + Health Canada + TGA | XL | the whole codebase currently speaks one regulator; the seam is the deliverable, not the countries |
| [#183](https://github.com/ChazY11/medradar/issues/183) — independent public timestamps, EDGAR first | XL | 0 of 375,378 rows carry one; EDGAR's column-oriented parallel arrays and `files[]` chain punish any naive join |
| [#184](https://github.com/ChazY11/medradar/issues/184) — AdCom via Federal Register notices | L | a data-modelling task wearing a scraper's clothes; `meeting_dates` is decades of inconsistent prose |
| [#185](https://github.com/ChazY11/medradar/issues/185) — NMPA provenance-first importer | L | judgement, not volume: GB18030, 械注准/械注进/械注许 semantics, a review gate, and auditability |
| [#186](https://github.com/ChazY11/medradar/issues/186) — USPTO bulk patents, snapshot-versioned | XL | streaming XML on a 4 GB host, CPC → track mapping, assignee disambiguation, patent families |
| [#187](https://github.com/ChazY11/medradar/issues/187) — one budget registry, one transport, real health | L | the least glamorous and most load-bearing; every other source lands on top of it |

`#187` ships no data. It is what makes `#182`–`#186` land safely instead of degrading the
platform, which is why it is written as infrastructure rather than as a new collector.

## How to claim one

1. Read the issue in full — it names the files, the reproduce commands and the done-when.
2. Comment with a **five-line plan**: what you will build first, what you will deliberately not
   build, how you will test it offline, what you expect to be hard.
3. A maintainer replies within **72 hours**. Sound plan → assigned. Conflict with something in
   flight → you are told why, in the same reply.
4. Ship in small PRs. CI runs the offline suite on CPython 3.10/3.11/3.12 plus a wheel install
   from a non-repo working directory.

Specificity is the only signal that counts. A five-line plan that names a file beats a
five-hundred-line plan that names a vision.

## The contract a contribution has to survive

These five are why the numbers are worth anything. They are not style preferences.

1. **Never invent data.** A blocked source returns `unavailable` and says why. A join that fails
   leaves the row `unknown` and counted. There is no fallback that fills a gap with a plausible
   value — `null` with a reason always beats an estimate.
2. **Standard library only.** The core must run on a bare Python 3.10+ with no `pip install`.
   New runtime dependencies will be declined kindly, and then declined.
3. **Docs before code** for anything that produces a number: `METHODS.md` and `SCHEMA.md` first.
   A metric without a written method is not a metric.
4. **Offline tests.** Every collector ships fixtures; the suite never touches the network.
5. **No lookahead.** Any feature may use only data timestamped `<= event_date`.

## The cultural rule

**Negative results get published.**

The README has a section titled "The negative results, which matter more". It reports that
approval events produced a significant abnormal return and CRL events did not, after Holm
correction, and prints both. The project's forecast registry records `0 studies with a public
claim` rather than relaxing a threshold to produce one.

If your work makes a published number worse, the work is still finished. Publish it, then say
what you would try next. A project that only reports its successes cannot be audited, and an
unauditable research tool is a press release.

## Conduct

Two things are not up for debate, and neither needs a code of conduct document to enforce:
argue with the evidence, never with the person; and treat a wrong number as an opportunity to
show the working, not as an accusation. Everything else — tone, language, length — is yours.

Chinese and English are both first-class here. Write in whichever lets you be precise. The
repository is English-first for durability, but no contribution has ever been declined for the
language it arrived in.

---

## 中文速查

- **不知道从哪开始：** 先读 `README.md` 的 Limitations（九条带数字的自我承认），再读 `GOOD_FIRST_ISSUES.md`。
- **不想写代码：** 三张字典（公司别名 / track / 中文产品名）就是最高价值的活。
- **想啃硬骨头：** 六个 `data-source` issue，见上表。
- **认领方式：** 留五行计划——先做什么、明确不做什么、怎么离线测、哪里预计最难。72 小时内回复。
- **五条规矩：** 不编数据、只用标准库、产生数字先写文档、采集器必须有离线夹具、不许用未来数据。
- **一条文化：** 负面结果照样发表。你的改动让某个数字变难看了，工作依然算完成。
- **提问分类：** 数据源提案走 Ideas（先用模板）、怎么跑 / 为什么这个数是 X 走 Q&A、
  展示成果走 Show and tell、**已发布数字错了请开 data_correction issue 而不是讨论**——数字需要一个永久链接。
