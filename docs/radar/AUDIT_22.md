# Audit 22 — rounds 20–29 of the second 200

Third audit of this segment. AUDIT_20 covered rounds 1–9, AUDIT_21 covered 10–19. This one covers 20–29 and asks two
questions: **are the two operator-gated clauses still flat** (and is continuing to spend rounds on them honest?), and
**does the defect class this segment keeps fixing still have an open source?**

## 1. The three gaps, measured 2026-11-30 (nightly snapshot)

| 条款 | 目标 | 第 19 轮 | 第 29 轮 | 十轮变化 |
| --- | --- | --- | --- | --- |
| (1) 专利申请人记录 / 受让人 | 3,000+ / 500+ | 365 / 129 | **365 / 129** | **0** |
| (2) 论文降级 | 291 篇有路径 | 167+118=285（未查 0） | 167 + 118 | 0（已满） |
| (3) 稳定入口 | 域名或 443 | 无，20 分钟轮换 | **无，20 分钟轮换** | 0 |

The capability table now prints 「持平」 next to each of the eight counters, and every one of them is flat. That is not a
reporting failure - it is the accurate description of a segment whose two remaining clauses need a person.

**(1) cannot move from code.** Ten more rounds on it produced: per-company refusal records with HTTP status, a
patent-hygiene rule that deleted 75 self-matches, and an honest statement of the 1.0 % assignee coverage. Zero applicant
rows. Every path to growth is an EPO key or a resolved host.

**(3) likewise.** Ten more rounds produced a measurement (20-minute session TTL) and a page that says the address cannot
be shared. Zero stable entries.

**A judgement this audit records rather than repeats:** rounds 20–29 spent 10 of 10 rounds on things that could move, and
none on re-attempting the two gates. That was the right allocation, and the snapshot now makes it visible without anyone
having to remember it.

## 2. Does the defect class still have an open source?

The class is **「用我们自己的状态解释数据的真相」**. Rounds 20–29 fixed four instances:

| 轮 | 缺陷 | 错的"原因" |
| --- | --- | --- |
| 22 | 试验缺口说「没有匹配到这个申办方」 | 我们只按 30 个公司名抓过 |
| 23 | 审计器把 46 条里的 21 条截断成半句 | 相邻字面量只读了第一段 |
| 25 | 一个 48 小时阈值判所有数据 | 静态档案与每夜快照的周期不同 |
| 29 | 计数器读不到时**省略**了键 | 未知被记成了"没有" |

Round 23 turned this into a machine rule (a gap naming a *filtered* collection must disclose the filter), and it has not
fired since — because the four later instances were **not about wording**. They were about arithmetic on truncated data,
one threshold for different cycles, and an unknown recorded as an absence. A text rule cannot see those.

**So the open source is not the prose; it is code that reads a partial view and reports it as the whole.** That class is
now covered in three places, each built this segment:

- `nightly.read()` returns `total_steps` / `truncated`, so a window cannot be called the whole (round 17).
- `-1` for "could not measure", distinct from `0` (round 29).
- `data_inventory` judges each dataset against its own cycle (round 25).

What is **not** covered: any export or page that slices a list without saying so. `export_audit` catches all-empty
columns, not truncated ones.

## 3. The defect this audit fixed — and the scanner that found it

Three times this segment a module-level page referenced a name defined only inside `pages_router`: `service` (15, 20) and
`_store` (21). Each shipped, each looked green because the test monkeypatched the binding that did not exist, and each
500'd in production. Round 15 covered `service` with a hand-written structural test; round 21 extended it by hand.

This audit replaced the hand-written test with a **general scan**: enumerate every name the factory binds (223 of them),
then report module-level functions that load one without binding it themselves.

**It immediately found a fourth defect — not one of the three:**

```
_resolve_compare_names:4616
    except Exception:                                     # no `as error`
        quiet.note("exists@3364", error)                  # NameError inside the handler
        return False
```

A failure that was supposed to be swallowed became a 500 the moment the SQL errored. The path is rare (a broken
`udi_company` table), which is exactly why nothing had found it in either 200-round segment.

Precision mattered more than reach: the first version reported **178** sites, all of them the function's own locals
sharing a name with a factory variable. Binding lambda parameters, nested `def`s, tuple for-targets, `AnnAssign` and
with-as first took the real count to 1, and after the fix to 0. A scanner that cries wolf gets switched off.

`closure scan` is now item 10 of the self-check, so the class cannot come back silently.

## 4. What the next audit should ask

1. Clause (1) and (3) will still be flat at round 39 unless a person acts. Should the page stop saying 「还在补」 and say
   「等一次运营动作」 instead — i.e. label the block as blocked rather than in progress?
2. Ten rounds produced one real defect found by a machine, one found by a scanner written to look for it, and eight rounds
   of features. Is that ratio acceptable, or is feature work outrunning correctness work?
3. The scan covers `pages.py` only. `device_view.py`, `trials.py` and `coverage.py` have the same shape of risk in
   principle — worth extending, or is one file enough?
