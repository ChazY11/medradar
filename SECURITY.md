# Security policy

## The honest threat model

For an app this small, the interesting attack surface is not code execution. It is **the numbers**.

MedRadar publishes figures that people may act on, and every figure comes from a source record
that a contributor could alter. A one-character change in `config/companies_device.json` can move
a company's event count by hundreds without any test failing, because the test checks that the
alias resolves — not that it is *right*.

So this file covers two classes, and the second is the one that matters.

## Class 1 — application security

In scope:

- the read-only site and its HTTP surface (`medradar web`, the built `docs/`);
- the API endpoints under `medradar/radar/api.py` and `medradar/product/api.py`;
- path traversal, injection, SSRF or unbounded resource use in any collector;
- credential handling: `OPENFDA_API_KEY` / `MEDRADAR_OPENFDA_API_KEY`, and the mode-checked key
  file (`MEDRADAR_OPENFDA_KEY_FILE` must not be group/world readable — that check exists, and a
  way around it is a bug);
- anything that lets a request to this project cause a request to a third party on the operator's
  behalf.

Out of scope, by design:

- the absence of authentication on the public site — it is a static artefact, not a service;
- rate limiting as a security control (it is a politeness control; see issue #187);
- self-XSS, missing security headers on a static page with no cookies, and reports that amount to
  "this site has no WAF".

## Class 2 — data integrity

This is the class we would most like to hear about privately first:

| Pattern | Why it is serious |
| --- | --- |
| A dictionary edit that changes a published number without changing any test | the moat is the dictionaries; poisoning one is the highest-leverage attack on the project |
| `published_at` set from a field that is not a publication timestamp | manufactures point-in-time evidence that does not exist |
| A metric computed from a live query when it claims to be a snapshot | the number drifts and becomes unauditable (see #186) |
| A "fallback" that fills a missing value with an estimate | the one thing the project promises never to do |
| A collector that reports `complete=True` without proof | silently converts a partial sweep into a dataset |
| Bulk source data redistributed in the repository against the publisher's terms | a licence violation that would take the whole repository down |

If you find one of these in the wild — including in *our own* committed data — open a
`data_correction` issue if it is already public and non-sensitive, or report it privately if it is
exploitable or not yet published.

## How to report

**Use GitHub's private reporting**: repository → **Security** tab → **Report a vulnerability**.
That opens a private advisory only the maintainer can see, and it keeps the record attached to the
repository.

Please include: what you did, what happened, what you expected, and the smallest reproduction. A
number that moved is worth more than a paragraph of theory — include the `git diff` if you have it.

**Do not** open a public issue for a Class 2 finding before it is fixed. A number that is wrong
right now is a live claim, and the fix should land before the discussion.

## What happens next

- Acknowledgement within **72 hours**.
- An assessment: is this affecting a published number today? If yes, it takes priority over
  everything else, including open feature work.
- A fix, a regression test that fails on the previous commit, and — if a published figure was
  affected — a public note saying which number was wrong and for how long. This project already
  publishes its negative results; a corrected number belongs in the same ledger.
- Credit in the advisory unless you ask not to be named.

## Supported versions

The project ships a single reference snapshot and expects operators to run current `main`. Fixes
land on `main`; there are no maintained release branches to backport to.

---

## 中文

**真实的威胁模型不是代码执行，是数字。** 站点很小，但发布的数字可能有人拿去做决定，而每个数字都来自
一条贡献者能改的记录。`config/companies_device.json` 里改一个字符，某家公司的计数可能变动几百，而
**测试不会红**——因为测试验的是"别名能解析"，不是"别名是对的"。

**两类问题：**

- **第一类 · 应用安全：** 站点/API 的注入、路径穿越、SSRF、采集器的资源失控、密钥处理
  （`MEDRADAR_OPENFDA_KEY_FILE` 的权限检查被绕过就是 bug）。**不算**的：静态站没有 WAF、公开站点没有
  鉴权、把限流当安全控制——限流是礼貌控制，见 #187。
- **第二类 · 数据完整性（更要紧）：** 改字典让发布数字变化但测试全绿、拿非发布时间的字段当
  `published_at`、声称快照却用实时查询算指标、用估算值填缺口、没有证据就报 `complete=True`、
  违反数据源条款转售批量数据。

**怎么报：** 仓库 → **Security** → **Report a vulnerability**（私有 advisory）。
请带最小复现；**数字挪了比一段理论值钱**，有 `git diff` 就贴。第二类在修好前请不要开公开 issue——
错的数字此刻是一条活着的声明，应该先落地修复。

**之后：** 72 小时内确认 → 评估是否影响当前已发布数字（影响则优先于一切功能开发）→ 修复 + 一个在上一
提交上会失败的回归测试 → 若影响到已发布数字，公开说明是哪个数字、错了多久。这个项目本来就公开发表
负面结果，更正过的数字属于同一本账。
