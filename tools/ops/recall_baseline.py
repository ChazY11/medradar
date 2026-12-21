#!/usr/bin/env python3
"""漏报基准 v0：拿 10 条**外部已知**的行业事件，问一个只能回答「有/没有」的问题。

**它不测准确率，只测发现。** 每条事件先用 company 与 product 两组词在**全库**里找，命中就记下
`first_observed_at` 与该条记录**自己的公开日期**之差（披露 → 发现的时延）；没命中就是「未发现」。
**未发现不是错误**——它是一条关于覆盖面的陈述，而且是这个产品最该被量的一条：如果外面的世界发生的事
我们看不见，那么页面多漂亮都没用。

两个数必须分开念（EVOLUTION-002 R20 实测 8/10 vs 1/10）：

  · `discovery_rate` —— 世界日期与样本日期相差 ≤ `SAME_EVENT_DAYS` 天，**是同一件事**；
  · `keyword_coverage` —— 只看「同公司 ∩ 同产品」出现在标题里，**不是**同一件事。

时延只在这一对日期**不自相矛盾**时才报：没有公开日期、没有观测时间，或者**观测时间早于公开日期**，都写
「时延 未核」并说清是哪一种，`latency_days` 为 `null`（2026-12-19 修：早于公开日期的那一行以前印出
**-14.0 天**，一个负数进了中位数，读起来像「发现得最快」）；日期不带时间或时区时按 **UTC** 解析，不按本机时区
（同一轮量到：`published_at="2024-02-20"` 在 TZ=Asia/Shanghai 的机器上变成 2024-02-19T16:00Z，世界日期印成
2024-02-19，时延 1.0 天印成 1.3 天）。

**「未发现」现在说出缺的是哪一边。** 一条未命中可能是三种完全不同的事：公司词与产品词各自都命中记录，但
没有一条标题同时含两者（**标题形态**，可修）；只有公司词命中（产品名在库里的写法不同）；两条词表在全库都是
0 条（**覆盖缺口**，是对来源的陈述）。以前三种都印同一个 `✗ 未发现`，R20 那两条漏报只能由人肉判定为「形态问题
而不是数据缺失」——现在由工具在**同一次全库扫描**里数出来（`miss_reason`、`company_only_rows`、
`product_only_rows`，以及一条例子标题）。

**样本自己的一行写坏了不会中断整轮。** `date` 不是日期的那一行判不了「同一件事」：`same_event` 是 `None`
（既不是同一件事，也不是另一件事），**不计入发现率的分母**（`events_rated` 写出分母是多少），行内标明
「样本日期不可用」并印出它的 id——位置在 `keyword_coverage` 里照旧，因为关键词检索从来不读样本日期。
以前 `_moment(event["date"] + "T00:00:00Z")` 直接抛 `ValueError`，10 条样本里 1 条写错，9 条一起没有结果。

**样本本身是 C 级证据。** `RECALL_BASELINE_V0.json` 里的日期与表述由本会话凭公开知识整理，
**没有逐条核一手公告**。所以：
  · 「我们发现了吗」——A 级（可直接查库复现）；
  · 「这件事确实发生在那个日期」——C 级（待核）。
两者不能混着引用。任何一条要写进对外材料前，先核一手来源。

**发现率的分母有多可信，和发现率一起印。** 发现的判定拿命中记录的世界日期比样本行**手填的** `date`，
所以那 10 个日期就是 `discovery_rate` 的分母，而一手来源只确认了其中 **5/10**（3 条漂了几百天，见
`docs/radar/RECALL_BASELINE_V0_RESULT.md` §五）。以前「同事件发现 1/10」在 10 条全确认和 1 条没确认时
印得一模一样。现在报告带 `date_verification`（`confirmed_of_rated` 与各判定的计数，JSON 里也有），
CLI 在发现率下一行印出来；核验产物（同名 `_VERIFICATION.json`）缺失、读不出、或者它的 `sample.sha256`
与本样本不符（**过期**）时写明是哪一种，并且**不套用**别人的判定——每一行照旧「未核」。

**同一个发现率在一个经一手来源确认过的分母上再算一次，两个数各带各的分母。** 既然只有 5/10 的日期被一手
来源确认，`1/10` 里那 3 行 drifted 用的日期在一手记录里并不存在。所以 CLI 在日期核验的下一行再印
`同事件发现·只算一手来源 confirmed 的日期 X/5`：分母只含 `sample_date_verdict == "confirmed"` 的行（手填
date 与一手记录相差 ≤ ±`SAME_EVENT_DAYS` 天），drifted / unverifiable / not_found / absent / error 一律不在
里面；核验产物不可用或过期时这个分母是空的（`discovery_rate_confirmed_dates` 为 `null`），不套用别人的判定。
两个分数**不能互换**——出厂 10 条样本在一条 Masimo 命中台账上实测 `1/10` 与 `1/5`（唯一那条同事件
`masimo-rad97-2024`，drift −19 天，正好是 5 条 confirmed 之一）。样本日期被一手来源否掉的行，连 id 与带符号
的天数一起印出来（JSON 里是 `sample_date_drifted`），让读者看见哪些行的 date 只是「样本这么写」。

**confirmed 日期的分子也有自己的时延中位数。** `latency_median_days` 数的是**样本手填 date** 判为同一件事的行
（其中含着 3 条 drifted 的日期），所以它答不了「一手来源确认过日期的那些命中，我们是多久看到的」。现在 CLI 在
confirmed 发现率那一行之后印 `同事件时延·一手来源 confirmed 的日期命中的行 X 天（N 条可计）`，JSON 里是
`confirmed_latency_median_days`、`confirmed_latency_n`、`confirmed_latency_inconsistent`。规则与头条时延相同
——每一行有没有数字仍由 `_latency_of` 决定（无公开日期 / 无观测时间 / 观测早于公开日期都不报数），最后一种
单独印 `时延 未核 N 条（一手来源 confirmed 的日期命中的行）`——**只差在行集**：`confirmed_dates_same_event` 那批
行，drifted 的行不在其中。没有一行 confirmed 时这个中位数是 `null`，CLI 也不印这一行。

**第三个分母：一手来源见证记录自己的日期（`witness.date`）。** 上面两行判的都是「样本手填的 date」（一个是全
样本，一个只留 confirmed），而 drifted 那 3 行的日期在一手记录里根本不存在。所以核验产物里每条见证记录自己
的日期（`witness.date`，一手来源真的印过的那天）再算一次：`同事件发现·只算一手来源见证记录的日期 X/8`，
判据不变（命中行世界日期与该日期相差 ≤ ±`SAME_EVENT_DAYS` 天），分母是**可检索且核验带日期见证的行**
（出厂样本 8/10；两条并购 `unverifiable`，没有见证记录）。drifted 的行**留在**这个分母里——它们的见证日期
一手记录里真的有；`discovery_rate_witness_dates` 为 `null` 当核验产物不可用/过期或没有一行带日期的见证。
三个分数**不能互换**：`1/10`（全样本手填 date）· `1/5`（confirmed 的 date）· `X/8`（见证记录 date）。
注意见证记录是「该查询最近的一手记录」，对 HawkOne 是 2022 年那条召回、不是样本描述的那次——所以这一行量
的是「一手来源当天打印的那条记录，我们看到了没有」，不是「样本描述的那次事件我们看到了没有」。

**见证日期的分子要指得到它数的那一行。** `witness_same_event` 只说「有匹配」，而分行列表印的始终是按样本 date 选的 `best`——合成台账（样本 date 2024-09-01、见证日期 2022-01-19；库里有世界日期 2022-01-20、2022-01-22 首次观测的召回与另一条世界日期 2025-06-03 的召回）实测：主行印「世界日期 2025-06-03 … 另一件事」，上一行却写「只算一手来源见证记录的日期 1/1」——分子的行在列表里找不到，印出来的那条属于另一件事。现在同一条匹配行以 `witness_best` 随结果返回（选取规则与其余同事件行相同：最早观测优先），CLI 在主行下印 `↑ 一手见证日期 …` 一行带它自己的世界日期、时延与依据；`other_event_witness_same` 计数「手填 date 判另一件事、一手见证日期判同一件事」的行，并在「其中：」行里说出来——否则「另一件事」读起来像「库里没有这件事的记录」，而上一行刚刚数到了一条。

**见证日期命中的行也有自己的时延中位数。** 见证日期那一行（`witness_dates_same_event`）数的是另一批行：
`latency_median_days` 数的是**样本手填 date** 判为同一件事的行，见证命中行各自的时延此前只出现在分行列表的
`↑` 行里，没有一个汇总——读者要问「一手来源那天打印的那些记录，我们是多久看到的」，只能一条条读。现在 CLI 在
见证发现率那行之后印 `同事件时延·一手见证日期命中的行 X 天（N 条可计）`，JSON 里是 `witness_latency_median_days`、
`witness_latency_n`、`witness_latency_inconsistent`。规则与 `latency_median_days` 相同：没有公开日期、没有观测
时间、或者观测早于公开日期，**不是**一个数，也不是 0（`_latency_of` 写明是哪一种），不进中位数；观测早于公开
日期的那种条数单独印出（`时延 未核 N 条（一手见证日期命中的行）`），因为排除本身就是一条数据发现。

**同一件事有多行时，时延取最早被观测到的那一行。** 时延是**披露 → 发现**，发现时刻是语料第一次见到它的
时间。同一件事在库里常有多行（原公告 + 转载/再版/不同来源），按世界日期离样本 date 最近来选会报到哪一行的
观测时间取决于重复行的世界日期：合成台账（样本 date 2024-02-05）实测，一条 2024-02-04 披露、2024-02-07
首次观测（3.0 天）的召回，旁边一条世界日期更近（2024-02-05）的再版首次观测于 2026-01-01，HEAD 的旧排序
把时延印成 **696.0 天**（`git show HEAD:tools/ops/recall_baseline.py` 跑同一台账复现）。现在
只在**同一件事**（世界日期在样本 date ± `SAME_EVENT_DAYS` 内）的行之间比较，取 `first_observed_at` /
`first_detected_at` 最早的一行；没有观测时间的同一件事行不能排在带观测时间的行前面；观测时间并列时按
世界日期距离、再按 id 定序。另一件事的行（世界日期在 ±90 天之外）即使观测得更早也不参与比较。见证日期匹配的行（`witness_best`）用同一规则选取。

只读。用法：

    python tools/ops/recall_baseline.py                      # 样本默认取仓库里的 docs/radar/RECALL_BASELINE_V0.json
    python tools/ops/recall_baseline.py --db /path/radar.db   # 台账默认 MEDRADAR_RADAR_DIR 或 /srv/medradar/data/radar
    python tools/ops/recall_baseline.py --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

#: The ledger, by the convention the rest of `tools/` uses (`MEDRADAR_RADAR_DIR` or the box path).
DEFAULT_DB = str(Path(os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar") / "radar.db")
#: **In the repository, next to the code.** Was `/srv/medradar/radar/app/docs/radar/RECALL_BASELINE_V0.json`
#: - the sample file is tracked (`docs/radar/RECALL_BASELINE_V0.json`), so a default pointing at one machine's
#: deploy layout meant `python tools/ops/recall_baseline.py` died on `FileNotFoundError` in **every** checkout
#: that is not that box (measured 2026-12-20: `--db` given, baseline omitted - the run ended in a traceback
#: before printing a single number, and the only way to learn the path was to read this file).
_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BASELINE = str(_REPO_ROOT / "docs" / "radar" / "RECALL_BASELINE_V0.json")

#: How close the world's own date has to be before a hit counts as **this** event.
#: EVOLUTION-002 R20 measured the difference this threshold makes: keyword coverage 8/10, same event 1/10.
SAME_EVENT_DAYS = 90

#: The primary-source date verification product sits next to the sample it verifies:
#: `RECALL_BASELINE_V0.json` → `RECALL_BASELINE_V0_VERIFICATION.json` (`tools/ops/recall_baseline_verify.py`).
_VERIFICATION_SUFFIX = "_VERIFICATION.json"
#: The verdicts `recall_baseline_verify.py` can give a sample date. `absent` is this tool's own word for a row
#: the artifact does not list at all - a row added after the verification ran is unverified, not confirmed.
_DATE_VERDICTS = ("confirmed", "drifted", "not_found", "unverifiable", "error", "absent")


def _verification_path(baseline_path: str) -> Path:
    """Where the date verification for **this** sample lives: a sibling file, derived from the sample's name."""
    sample = Path(baseline_path)
    return sample.with_name(sample.stem + _VERIFICATION_SUFFIX)


def _date_verification(baseline_path: str) -> dict:
    """Per-event **date** verdicts from the primary-source verification, or the stated reason there are none.

    `discovery_rate` is decided by comparing each hit's world date with the **sample row's own `date`**. That
    date is C-grade: hand-compiled from public knowledge, and only **5/10** of the shipped sample had been
    checked against a primary source when the verification product was generated
    (`docs/radar/RECALL_BASELINE_V0_RESULT.md` §五), three of them drifting by hundreds of days. Nothing in the
    run said so - 「同事件发现 1/10」 printed identically whether every date was confirmed or none was, so the
    founder's metric could be quoted without the one fact that decides how far to trust its denominator.

    The artifact names the sha256 of the sample it verified. Verdicts about a **different** sample say nothing
    about this run's denominator, so a mismatch is reported as `stale` and the verdicts are **not** applied -
    the run then has no date verdicts rather than the wrong ones.
    """
    path = _verification_path(baseline_path)
    state = {"path": str(path), "available": False, "stale": False, "reason": None,
             "checked_at": None, "verdicts": {}}
    if not path.is_file():
        state["reason"] = ("no date verification next to this sample "
                           f"({path.name} is absent): every sample date is unverified")
        return state
    try:
        artifact = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:  # a corrupt artifact is a stated reason, not a traceback
        state["reason"] = f"date verification could not be read: {exc}"
        return state
    state["available"] = True
    state["checked_at"] = artifact.get("checked_at")
    sample_sha = hashlib.sha256(Path(baseline_path).read_bytes()).hexdigest()
    recorded_sha = ((artifact.get("sample") or {}).get("sha256"))
    if recorded_sha != sample_sha:
        state["stale"] = True
        state["reason"] = (f"the verification verified a different sample file (recorded "
                           f"{(recorded_sha or 'nothing')[:12]}, this sample {sample_sha[:12]}) - "
                           f"re-run tools/ops/recall_baseline_verify.py")
        return state
    for event in artifact.get("events") or []:
        event_id = event.get("id")
        if not event_id:
            continue
        witness = event.get("witness")
        state["verdicts"][event_id] = {
            "verdict": event.get("verdict"),
            "drift_days": event.get("drift_days"),
            "sample_date": event.get("sample_date"),
            # The **witness record's own date** (`witness.date`): the primary-source date this row's hand-typed
            # `date` was checked against. Carried so the run can judge hits against a date a primary source
            # actually printed (`discovery_rate_witness_dates`) instead of only excluding unconfirmed rows.
            # A witness that is not an object (hand-edited artifact) has no date - never a traceback.
            "witness_date": witness.get("date") if isinstance(witness, dict) else None,
        }
    return state


def _ro(db: str) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def _moment(text: str) -> datetime:
    """A row's own timestamp, as UTC. A naive value (a date with no time, or no offset) is **UTC**, never local.

    Measured on this box (TZ=Asia/Shanghai, 2026-12-19): `published_at = "2024-02-20"` parsed as local midnight
    and became 2024-02-19T16:00Z, so `world_date` printed **2024-02-19** - a date the row does not carry - and a
    row first observed 2024-02-21T00:00Z printed a latency of **1.3 天** where disclosure to discovery is 1.0.
    Whichever machine ran the tool was inside the number, and inside the ±90-day `same_event` decision.
    """
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def _parse_or_none(text) -> datetime | None:
    """A row's date, or None when it is absent or not a date. Never raises: one bad string must not end a run."""
    if not text:
        return None
    try:
        return _moment(text)
    except (AttributeError, TypeError, ValueError):
        return None


def _first_dated(*values) -> str | None:
    """The first of these dates that **parses**, so a malformed one falls through to the next.

    `event_at or published_at` fell back only when `event_at` was empty: a non-empty string that is not a date
    (e.g. `not-a-date`) was kept as the row's world date, `_parse_or_none` then turned it into None, and the row
    read `世界日期未核` / `另一件事` **while the same row's latency was computed from `published_at`** - the tool
    called a date unusable in one column and used it in the next. The declared rule
    (`RECALL_BASELINE_V0.json` → `match_rule.world_date`) says 「缺失或格式不对时退回 published_at」; measured on
    a synthetic ledger 2026-12-20: event_at `not-a-date`, published_at `2024-02-20`, sample date `2024-05-01`
    printed `world_date: null`, `same_event: false`, `discovery_rate 0.0` beside `latency 5.0 天`
    (`published_at→first_observed_at`).
    """
    for value in values:
        if _parse_or_none(value) is not None:
            return value
    return None


def _sides(title: str, company_any: list[str], product_any: list[str]) -> tuple[bool, bool]:
    """Which of the two word lists this title satisfies. A hit needs **both**, on the **same** title."""
    lowered = (title or "").lower()
    return (any(word.lower() in lowered for word in company_any),
            any(word.lower() in lowered for word in product_any))


def _matched(title: str, company_any: list[str], product_any: list[str]) -> bool:
    company, product = _sides(title, company_any, product_any)
    return company and product


def _words_hit(title: str, words: list[str]) -> list[str]:
    """Which of the sample row's own words are in **this** title.

    A hit is `company ∩ product` on one title, and until now the report only said 「命中」 - never which word
    made it a hit. Measured on the shipped sample (`docs/radar/RECALL_BASELINE_V0_VERIFICATION.json`, 2026-12-20):
    `masimo-rad97-2024` declares three product words (`Rad-97`, `Radical`, `pulse oximeter`), the 2024 primary
    recall is about a **Rad-G**, and the only one of the three in that record's description is the family word
    `pulse oximeter`. The run counted it in the discovery-rate numerator as 「同一件事」 with nothing on the line
    saying the model name never matched - the one fact §五 of the result document had to say by hand.

    No new judgement is added here: **which** words are "generic" is the reader's call, not the tool's. The
    words that matched are printed with how many words the sample offered, so a hit on one family word out of
    three is visible on the line that claims it.
    """
    lowered = (title or "").lower()
    return [word for word in words if word.lower() in lowered]


def _matched_words_text(row: dict, item: dict | None = None) -> str:
    """`命中词 公司 Masimo（1/1） · 产品 pulse oximeter（1/3）` - the words that made a hit a hit.

    Printed on the hit line and on the witness `↑` line, each with **how many** words the sample row offered,
    so `1/3` says at a glance that only a family word matched. `item` is the candidate row when it is not the
    result row itself (the witness hit), so the `↑` line names the words of the row it prints.
    """
    source = row if item is None else item

    def _side(words: list[str], offered) -> str:
        joined = " / ".join(str(word) for word in words)
        return joined if offered is None else f"{joined}（{len(words)}/{offered}）"

    return (f"命中词 公司 {_side(source.get('company_words_matched') or [], row.get('company_words_offered'))}"
            f" · 产品 {_side(source.get('product_words_matched') or [], row.get('product_words_offered'))}")


def _word_lists(event: dict) -> tuple[list[str], list[str], dict | None]:
    """The sample row's two word lists, or **why they cannot be used to search**.

    These two lists are the search input, so an unusable one is not a finding about the corpus — it is the
    sample row being broken, the same shape as a `date` that is not a date. Measured on a synthetic ledger
    2026-12-21 (one Masimo Rad-97 recall as the corpus, a 2024 sample row):

    * `"product_any": "Axonics"` (a bare string, not a list) was iterated **character by character**, so the
      word `a` matched the unrelated Masimo title: `found 1 / discovery_rate 1.0`;
    * `"product_any": ["", "Axonics"]` — the empty string is in **every** title — matched a Medtronic HawkOne
      recall: `found 1`;
    * `"product_any": [780]` raised `AttributeError: 'int' object has no attribute 'lower'` and ended the run;
    * `"product_any": []` came back as `miss_reason: product_words_absent` — the reader was told the corpus
      spells the product differently, when the row had simply never named a product;
    * a missing `product_any` key raised `KeyError` and ended **all ten** events.

    So all five are one condition: the row cannot be **searched**, which is neither found nor missed. It leaves
    both denominators and is counted with its id, and the field and the problem are named so the row can be
    fixed — the same treatment an unusable sample `date` already gets.
    """
    lists: list[list[str]] = []
    for field in ("company_any", "product_any"):
        if field not in event:
            return [], [], {"field": field, "problem": "missing"}
        value = event[field]
        if isinstance(value, str) or not isinstance(value, (list, tuple)):
            return [], [], {"field": field, "problem": "not_a_list"}
        if not value:
            return [], [], {"field": field, "problem": "empty"}
        for word in value:
            if not isinstance(word, str):
                return [], [], {"field": field, "problem": "word_not_a_string"}
            if not word.strip():
                return [], [], {"field": field, "problem": "blank_word"}
        lists.append(list(value))
    return lists[0], lists[1], None


def _miss_reason(company_only: int, product_only: int) -> str:
    """Why nothing matched - three different situations 「未发现」 used to print as one word.

    R20's two misses were written up by hand as 「词表与标题形态对不上，不是覆盖缺口」
    (`docs/radar/RECALL_BASELINE_V0_RESULT.md` §三) and the tool could not say it: it printed the same
    `✗ 未发现` for a company that never appears in the corpus at all and for a company that appears in one
    title while the product appears in another. The founder's number is the discovery rate, so a miss has to
    say which kind of gap it is - a source we do not cover, or a title whose shape the two word lists cannot
    join. Counted in the same pass that already reads every row, so the corpus is still scanned once per event.
    """
    if company_only and product_only:
        return "split_across_titles"
    if company_only:
        return "product_words_absent"
    if product_only:
        return "company_words_absent"
    return "absent_from_corpus"


def search(connection: sqlite3.Connection, event: dict, witness_date: str | None = None) -> dict:
    """Was it ever seen, when did the world say it happened, and how late did we see it.

    Corpus-wide match, because `first_observed_at` is our ingestion clock: a backfilled 2021 recall has a 2021
    `event_at` and a 2026 `first_observed_at`, so filtering by a window around 2021 would exclude it by
    construction (measured: 0 of 10 that way, which was a fact about the query). No window is applied here and
    the report no longer prints one; the only time test is `SAME_EVENT_DAYS` below, which decides whether a hit
    is **this** event.

    Latency is **disclosure → discovery**: `first_observed_at` minus the row's own public date, not minus the
    sample's hand-entered date. Measured on a synthetic ledger 2026-12-11: a recall disclosed 2024-02-20 and
    first observed 2024-02-25 printed **−66.0 天** before this fix, because the sample date was 2024-05-01 -
    a negative latency for a five-day discovery. A row with no date at all still printed a number
    (1,041.0 天) while the same line said 「世界日期未核」.

    For an **intel event** the disclosure is `source_published_at` - when the source published it - falling back
    to `event_date` when that is missing or malformed, which is the pair `medradar/radar/latency.py` reads. This
    tool used to take `event_date` alone, i.e. occurrence -> discovery, while the observation path already used
    disclosure -> discovery; the same ledger therefore answered 「披露到发现的延迟」 two different ways depending
    on which table the hit came from.

    A missing public date, a missing observation clock, or an observation **before** the row's own publication
    date all give `latency_days: null` and name the reason; a negative number is a contradiction in the row, not
    a fast discovery, and it no longer enters the median.
    """
    # A malformed sample date must not end the run: the sample file is hand-compiled prose (grade C) and it is
    # the one input a human edits, so it is the likelier place for a bad string. `_moment(event["date"] + "T00:00:00Z")`
    # raised `ValueError: Invalid isoformat string` and aborted all 10 events - the same shape already fixed for a
    # ledger row's `event_at`. A row whose own date cannot be parsed is not judged "same event" at all
    # (`same_event: None`) rather than silently counted as **another** event, and it leaves the discovery-rate
    # denominator instead of being hidden inside it.
    date = _parse_or_none(event.get("date"))
    # The primary-source **witness record's** own date, when the verification product gave one. Hits are judged
    # against it exactly as they are against `date` (same ±`SAME_EVENT_DAYS` rule), so the run can answer
    # 「那条一手记录我们看到了没有」 on a date a primary source printed rather than on the sample's hand-typed
    # date. `None` when there is no usable witness date: the row then carries `witness_same_event: null` and
    # leaves that denominator, exactly as an unparseable `date` leaves the sample-date one.
    witness = _parse_or_none(witness_date)
    witness_iso = witness.strftime("%Y-%m-%d") if witness is not None else None
    # The sample row's two word lists are the search input. An unusable one is the **sample row** being broken,
    # not a finding about the corpus (see `_word_lists`), so it is checked **before** the scan: a bare string is
    # not iterated character by character, `["", ...]` is not a word that is in every title, an int never
    # reaches `.lower()`, an empty list is not reported as "the corpus spells the product differently", and a
    # missing key does not end the run with `KeyError`. The row is neither found nor missed: it leaves both
    # denominators and names the field and the problem so it can be fixed.
    company_any, product_any, words_problem = _word_lists(event)
    if words_problem is not None:
        return {"id": event.get("id"), "found": False, "sample_date_invalid": date is None,
                "sample_words_invalid": True, "sample_words_problem": words_problem,
                "witness_date": None, "witness_same_event": None,
                "reason": (f"sample row's word lists cannot be used to search: "
                           f"{words_problem['field']} is {words_problem['problem']}")}
    # Corpus-wide means **every** row. Both scans used to read `ORDER BY <observed> LIMIT 400000` into
    # `.fetchall()`: past 400,000 rows the ascending limit keeps the **oldest** rows and silently drops the
    # newest ones - and a dropped hit is printed as 「未发现」, which is a coverage claim, not a query note.
    # Measured on a synthetic ledger 2026-12-20: 400,000 filler observations from 2020 plus one Masimo Rad-97
    # recall (event_at 2024-02-20, first_observed_at 2024-02-25, sample date 2024-05-01) printed `found 0 /
    # missed 1 / discovery_rate 0.0`; with the cap removed it prints `found 1 / discovery_rate 1.0 / 5.0 天`.
    # The cursor is iterated instead of fetched so removing the cap does not load the ledger into memory;
    # `observation.first_observed_at` is indexed (`ix_obs_first_observed`), so no sort is needed either.
    hits: list[dict] = []
    company_only = product_only = 0
    company_example = product_example = None

    def _tally(title: str) -> bool:
        """True when `title` matches both word lists. Otherwise count the side that did match, and keep one
        example title, so a miss can say **which** word list failed instead of printing 「未发现」 for all three."""
        nonlocal company_only, product_only, company_example, product_example
        company, product = _sides(title, company_any, product_any)
        if company and product:
            return True
        if company:
            company_only += 1
            company_example = company_example or (title or "")[:120]
        elif product:
            product_only += 1
            product_example = product_example or (title or "")[:120]
        return False

    for row in connection.execute(
            "SELECT observation_id, source, title, first_observed_at, event_at, published_at"
            " FROM observation ORDER BY first_observed_at"):
        record = dict(row)
        if _tally(record["title"]):
            hits.append(record)

    # The disclosure clock for an intel event is the source's **publication** time (`source_published_at`), not
    # `event_date`: `event_date` is when the thing happened, which can sit well before anyone published it (a
    # recall initiated 2024-02-15 and posted 2024-02-20). `medradar/radar/latency.py` already reads
    # `source_published_at or event_date`; this tool read `event_date` alone, so the ledger carried two
    # definitions of 「披露时刻」. The column is asked for by name because slim test fixtures build an
    # `intel_event` without it - the same guard `medradar/radar/api.py` uses - and production has it (store.py).
    event_columns = {str(row[1]) for row in connection.execute("PRAGMA table_info(intel_event)")}
    published = ("source_published_at" if "source_published_at" in event_columns
                 else "NULL AS source_published_at")
    event_hits: list[dict] = []
    for row in connection.execute(
            f"SELECT event_id, event_type, title, first_detected_at, event_date, {published}"
            " FROM intel_event ORDER BY first_detected_at"):
        record = dict(row)
        if _tally(record["title"]):
            event_hits.append(record)

    candidates: list[dict] = []
    for hit in hits:
        # `world_date` = when the thing happened in the world (used to decide "same event");
        # `disclosed` = candidates for when it became public, in order (used for the disclosure→discovery
        # latency). A list rather than one value so a malformed `published_at` falls back to `event_at`
        # instead of turning the latency into a blank.
        candidates.append({"kind": "observation", "source": hit["source"], "title": hit["title"][:120],
                           "seen_at": hit["first_observed_at"], "id": hit["observation_id"],
                           "company_words_matched": _words_hit(hit["title"], company_any),
                           "product_words_matched": _words_hit(hit["title"], product_any),
                           "world_date": _first_dated(hit.get("event_at"), hit.get("published_at")),
                           "disclosed": (("published_at", hit.get("published_at")),
                                         ("event_at", hit.get("event_at"))),
                           "seen_basis": "first_observed_at"})
    for hit in event_hits:
        candidates.append({"kind": "event", "source": hit["event_type"], "title": hit["title"][:120],
                           "seen_at": hit["first_detected_at"], "id": hit["event_id"],
                           "company_words_matched": _words_hit(hit["title"], company_any),
                           "product_words_matched": _words_hit(hit["title"], product_any),
                           "world_date": _first_dated(hit.get("event_date")),
                           "disclosed": (("source_published_at", hit.get("source_published_at")),
                                         ("event_date", hit.get("event_date"))),
                           "seen_basis": "first_detected_at"})

    if not candidates:
        return {"id": event["id"], "found": False, "sample_date_invalid": date is None,
                "sample_words_invalid": False, "sample_words_problem": None,
                # The witness date is still reported, and `witness_same_event` is **False** (a real miss on that
                # record's date) rather than null - null is for "no witness date to judge against".
                "witness_date": witness_iso,
                "witness_same_event": False if witness is not None else None,
                "witness_best": None,
                # Why it is missing, not just that it is. `company_only_rows` / `product_only_rows` count whole
                # rows in the corpus that satisfy **one** word list; both nonzero means the words are in
                # different titles (a shape problem, fixable); both zero means the pair is not in the corpus
                # at all (a coverage statement about the sources). Measured on a synthetic ledger 2026-12-20:
                # Boston Scientific in an 8-K title and Axonics in a recall title, no title carrying both,
                # printed `✗ bsx-axonics-2024 未发现` - identical to a company the corpus never mentions.
                "miss_reason": _miss_reason(company_only, product_only),
                "company_only_rows": company_only,
                "product_only_rows": product_only,
                # The first such title in scan order (oldest observation first) - one example, for the reader
                # to see the shape that failed to join.
                "company_only_example": company_example,
                "product_only_example": product_example,
                "company_words_offered": len(company_any), "product_words_offered": len(product_any),
                "reason": "no observation or event title matched company ∩ product anywhere in the corpus"}

    def _world(item: dict) -> datetime | None:
        """The world's own date for a candidate, or None when the row carries no usable one."""
        return _parse_or_none(item.get("world_date"))

    def _rank(item: dict) -> tuple[int, float]:
        """A candidate the world dates outranks one it does not.

        An undated row used to borrow the baseline's own date and score distance **0**, so it beat every dated
        row: the event was reported "world date not verified" while a dated match for the same event sat further
        down the same list. Nearest dated row first; undated rows only when nothing is dated.
        """
        world = _world(item)
        if world is None:
            return (1, 0.0)
        if date is None:
            # Nothing to measure distance against: take the earliest dated row, i.e. the first time the corpus
            # met this company ∩ product. Deterministic, and only reachable from a sample row with no usable date.
            return (0, world.timestamp())
        return (0, abs((world - date).total_seconds()))

    def _seen(item: dict) -> datetime | None:
        """When the corpus first observed this row (`first_observed_at` / `first_detected_at`), or None."""
        return _parse_or_none(item.get("seen_at"))

    def _is_same_event(item: dict, reference: datetime | None = None) -> bool:
        """The row's own world date is within ±SAME_EVENT_DAYS of `reference` (default: the sample date)."""
        row_world = _world(item)
        ref = date if reference is None else reference
        return (row_world is not None and ref is not None
                and abs((row_world - ref).total_seconds()) <= SAME_EVENT_DAYS * 86400)

    def _best_same_event(items: list[dict], reference: datetime) -> dict:
        """**Earliest observation wins**, not the row nearest the reference date.

        `时延` is disclosure → discovery, so when several rows are the same event the number is the first
        time the corpus met it. Ranking by world-date proximity reported the latency of whichever duplicate
        sat nearest the reference date: measured on a synthetic ledger (sample date 2024-02-05) holding a
        2024-02-04 disclosure first observed 2024-02-07 (3.0 天) beside a later duplicate of the same recall,
        world date 2024-02-05, first observed 2026-01-01: the old ranking printed **696.0 天**. A row with no
        observation time cannot be the discovery while another same-event row carries one; ties break on
        world-date distance, then id, so the choice is deterministic. Used for the sample's own date and for
        the primary-source witness date, so both denominators pick rows by the same rule.
        """
        with_clock = [item for item in items if _seen(item) is not None]
        if with_clock:
            return min(with_clock, key=lambda item: (_seen(item).timestamp(),
                                                     abs((_world(item) - reference).total_seconds()),
                                                     str(item.get("id"))))
        return min(items, key=lambda item: abs((_world(item) - reference).total_seconds()))

    def _latency_of(item: dict) -> dict:
        """Disclosure → discovery for **one** candidate row, from that row's own public date.

        No public date, no latency: printing one against the sample's date is how a row labelled
        「世界日期未核」 carried a confident number. Used for the row the report shows and for the row the
        witness date matched, so both print the column under the same rules.
        """
        disclosed = disclosed_basis = None
        for basis_name, raw in item.get("disclosed", ()):
            disclosed = _parse_or_none(raw)
            if disclosed is not None:
                disclosed_basis = basis_name
                break
        seen = _parse_or_none(item.get("seen_at"))
        latency = conflict = None
        if disclosed is None:
            missing = "disclosed"
        elif seen is None:
            missing = "observed"
        elif seen < disclosed:
            # `first_observed_at` before the row's own publication date: the two dates contradict each other,
            # and a negative number is a data problem, not a discovery speed. Measured on a synthetic ledger
            # 2026-12-19: a row read exactly this way printed 「同事件时延中位数 -14.0 天」 and the negative
            # entered the median as if it were the fastest discovery in the sample. No number, and the line
            # names the two dates that clash.
            missing = "observed_before_disclosed"
            conflict = {"disclosed_date": disclosed.strftime("%Y-%m-%d %H:%M UTC"),
                        "seen_date": seen.strftime("%Y-%m-%d %H:%M UTC"),
                        "disclosed_basis": disclosed_basis, "seen_basis": item.get("seen_basis")}
        else:
            missing = None
            latency = round((seen - disclosed).total_seconds() / 86400, 1)
        return {"latency_days": latency, "latency_missing": missing, "latency_conflict": conflict,
                "latency_basis": (f"{disclosed_basis}→{item.get('seen_basis')}"
                                  if latency is not None else None)}

    same_candidates = [item for item in candidates if _is_same_event(item)] if date is not None else []
    if same_candidates:
        same_event = True
        best = _best_same_event(same_candidates, date)
    else:
        # `None` when the sample's own date is unusable: not judged, which is neither "this event" nor "another".
        same_event = None if date is None else False
        best = min(candidates, key=_rank)
    world = _world(best)
    latency = _latency_of(best)

    # **Which row the witness-date denominator counted.** `witness_same_event` says a row within ±90 天 of the
    # witness date exists, but the line printed for the event showed `best` - the row nearest the **sample's**
    # date - so a drifted row read `世界日期 2025-06-03 ... · 另一件事` while the witness line above it said
    # `同事件发现·只算一手来源见证记录的日期 1/1 (100.0%)`. Measured on a synthetic ledger 2026-12-21
    # (HawkOne sample 2024-09-01, witness 2022-01-19; ledger holds a 2022-01-20 recall observed 2022-01-22
    # and a 2025-06-03 recall): the witness numerator had no row behind it the reader could see, and the row
    # it did show belonged to another event. The matching row is now picked by the same earliest-observation
    # rule and carried as `witness_best`, with its own latency, so the numerator is traceable to a record.
    witness_same_items = ([item for item in candidates if _is_same_event(item, witness)]
                          if witness is not None else [])
    witness_best = None
    if witness_same_items:
        picked = _best_same_event(witness_same_items, witness)
        picked_world = _world(picked)
        witness_best = {"id": picked.get("id"), "kind": picked.get("kind"), "source": picked.get("source"),
                        "title": picked.get("title"),
                        "world_date": picked_world.strftime("%Y-%m-%d") if picked_world is not None else None,
                        # The words that made it a hit belong to the row being printed, so the `↑` line carries
                        # its own - a witness hit on a family word is the same kind of statement as a headline one.
                        "company_words_matched": picked.get("company_words_matched") or [],
                        "product_words_matched": picked.get("product_words_matched") or [],
                        **_latency_of(picked)}

    # `world_date` is the *parsed* date (or None): a malformed `event_at` must read as "not verified",
    # not be passed to the report as a raw string that then prints as 「另一件事」.
    return {"id": event["id"], "found": True, "best": best,
            "sample_date_invalid": date is None,
            "sample_words_invalid": False, "sample_words_problem": None,
            "world_date": world.strftime("%Y-%m-%d") if world is not None else None,
            "latency_days": latency["latency_days"],
            "latency_missing": latency["latency_missing"],
            "latency_conflict": latency["latency_conflict"],
            "latency_basis": latency["latency_basis"],
            "observations": len(hits), "events": len(event_hits),
            # How many words the sample row offered, so the matched-word column can say `3 个里命中 1 个`
            # instead of an unreadable single word: a family word out of three is not the same evidence as a
            # model name out of one.
            "company_words_offered": len(company_any), "product_words_offered": len(product_any),
            "same_event": same_event,
            "date_agrees_with_world": same_event,
            # Judged on the primary-source witness record's own date, by the same ±SAME_EVENT_DAYS rule. `None`
            # when there is no witness date (no artifact, stale artifact, unverifiable row, unparseable date).
            "witness_date": witness_iso,
            "witness_same_event": bool(witness_same_items) if witness is not None else None,
            # The corpus row that judgment rests on (earliest observation among the witness-date matches), or
            # None when this row is not a witness-date hit. `witness_same_event` alone named a numerator no
            # row in the listing could be matched to.
            "witness_best": witness_best}


def run(db: str, baseline_path: str) -> dict:
    baseline = json.loads(Path(baseline_path).read_text(encoding="utf-8"))
    # The date verification is read **before** the scan so each row can be judged against the primary-source
    # witness record's own date (`witness.date`) as well as the sample's hand-typed `date`. Verdicts about a
    # **different** sample file say nothing about this run, so a stale artifact carries no witness dates either.
    verification = _date_verification(baseline_path)
    verdicts_apply = verification["available"] and not verification["stale"]
    connection = _ro(db)
    try:
        results = [search(connection, event,
                          witness_date=(((verification["verdicts"].get(event.get("id")) or {})
                                         .get("witness_date")) if verdicts_apply else None))
                   for event in baseline["events"]]
    finally:
        connection.close()
    found = [item for item in results if item["found"]]
    same_event = [item for item in results if item.get("same_event")]
    latencies = [item["latency_days"] for item in same_event if item.get("latency_days") is not None]
    total = len(results)
    # A sample row whose own `date` is not a date cannot be judged "this event or another", so it is **out of
    # the discovery-rate denominator** and counted separately with its id - never left in as a silent `False`,
    # which would report a data problem as a missed detection. Keyword coverage still counts it: the search
    # never used the sample date, so dropping it there would throw away a real statement about coverage.
    # A sample row whose word lists cannot be searched is **also** unrated: it is neither a hit nor a miss, and
    # it is not a coverage statement either - the question was never asked of the corpus. It leaves both
    # denominators (`events_rated` for discovery rate, `events_searchable` for keyword coverage) and is counted
    # with its id and the field/problem, the same treatment a broken sample `date` gets.
    unsearchable = [item for item in results if item.get("sample_words_invalid")]
    searchable = total - len(unsearchable)
    unrated = [item for item in results
               if item.get("sample_date_invalid") or item.get("sample_words_invalid")]
    rated = total - len(unrated)

    # The denominator of the founder's metric is the sample's own `date`, which is C-grade evidence until a
    # primary source confirms it. Carry that grade into the report so 「同事件发现 1/10」 cannot be quoted
    # without the sentence that says how many of the ten dates were checked (and how many drifted).
    # (`verification` and `verdicts_apply` were resolved before the scan: a stale artifact leaves every row
    # unverified rather than applying verdicts - and witness dates - that were not about these rows.)
    rated_items = [item for item in results
                   if not (item.get("sample_date_invalid") or item.get("sample_words_invalid"))]
    rated_ids = [item.get("id") for item in rated_items]
    for item in results:
        verdict = verification["verdicts"].get(item.get("id")) if verdicts_apply else None
        item["sample_date_verdict"] = verdict["verdict"] if verdict else None
        item["sample_date_drift_days"] = verdict["drift_days"] if verdict else None
    verdict_counts = {name: 0 for name in _DATE_VERDICTS}
    if verdicts_apply:
        for event_id in rated_ids:
            # A rated row the artifact never listed is **unverified**, not confirmed: `absent` keeps it out of
            # the confirmed column instead of silently shrinking the denominator. An unrecognised verdict
            # string is counted the same way, never invented as a new column.
            verdict = verification["verdicts"].get(event_id) or {}
            name = verdict.get("verdict")
            verdict_counts[name if name in _DATE_VERDICTS else "absent"] += 1
    # 「同事件发现 1/10」 的分母是十个人手填的日期，而一手来源只确认了其中 5 个（见 `_date_verification`）。
    # 所以同一个发现率**在一个经一手记录确认过的分母上再算一次**：只保留 `sample_date_verdict == "confirmed"`
    # 的行 —— 手填 date 与一手记录相差 ≤ `SAME_EVENT_DAYS` 天。drifted / unverifiable / not_found / absent /
    # error 的行**不在**这个分母里：它们的 date 是「样本这么写」，不是「一手来源这么说」。两个数各自写出自己的
    # 分母，因为 1/10 和 1/5 说的是两件不同的事，谁把 1/5 当 10% 引用就又多了一个对错题上的数。
    # 核验产物不可用或过期时这个分母是空的（rate 为 None），不套用别人的判定。
    confirmed_items = [item for item in rated_items
                       if verdicts_apply and item.get("sample_date_verdict") == "confirmed"]
    confirmed_same = [item for item in confirmed_items if item.get("same_event")]
    confirmed_rate = round(len(confirmed_same) / len(confirmed_items), 3) if confirmed_items else None
    # 「披露到发现的延迟」在**一手来源确认过的日期**上是什么数，此前没有一行回答：`confirmed_dates_same_event`
    # 只有一个计数，时延却只在整个 headline 分母（含 3 条 drifted）与见证日期分母上算。这两个中位数**只差在行集**，
    # 不差在规则：每一行有没有数字仍由 `_latency_of` 决定（无公开日期 / 无观测 / 观测早于公开日期都不报数），
    # 最后一种与 headline 一样被计数而不是被悄悄丢掉。
    confirmed_latencies = [item["latency_days"] for item in confirmed_same
                           if item.get("latency_days") is not None]
    confirmed_latency_inconsistent = sum(
        1 for item in confirmed_same if item.get("latency_missing") == "observed_before_disclosed")
    # 第三个分母：**一手来源见证记录自己的日期**（`witness.date`），不是样本手填的 date，也不是「只留 confirmed」。
    # 它回答的是一个比前两个都更靠近事实的问题：「一手来源当天打印的那条记录，我们看到了没有」。判据与发现率
    # 相同（命中行世界日期与该日期相差 ≤ `SAME_EVENT_DAYS` 天），但分母不同：可检索、且核验产物给了一条带日期的
    # 见证记录的行（出厂样本 8/10 —— 两条并购是 unverifiable，没有见证记录）。drifted 的行**留在**这个分母里：
    # 它们的见证日期是一手来源真的印过的日期，而不是手填的那个。核验产物缺失/过期时没有见证日期（rate 为 null）。
    witness_items = [item for item in results
                     if item.get("witness_date") and not item.get("sample_words_invalid")]
    witness_same = [item for item in witness_items if item.get("witness_same_event")]
    witness_rate = round(len(witness_same) / len(witness_items), 3) if witness_items else None
    # 时延也在这同一个分母上算一次。`latency_median_days` 数的是**样本手填 date** 判为同一件事的行；
    # 见证日期那一行 (`witness_dates_same_event`) 数的是另一批行，它们各自的时延只出现在分行列表的 `↑` 行里，
    # 没有一个汇总——读者要问「一手来源那天打印的那些记录，我们是多久看到的」，只能一条条读。
    # 规则与 `latency_median_days` 相同：没有公开日期、没有观测时间、或者观测早于公开日期，**不是**一个数，
    # 也不是 0（`_latency_of` 对这三种都返回 `latency_days=None` 并写明是哪一种），因此也不进这个中位数。
    witness_latencies = [item["witness_best"]["latency_days"] for item in witness_same
                         if isinstance(item.get("witness_best"), dict)
                         and item["witness_best"].get("latency_days") is not None]
    witness_latency_inconsistent = sum(
        1 for item in witness_same
        if isinstance(item.get("witness_best"), dict)
        and item["witness_best"].get("latency_missing") == "observed_before_disclosed")
    # The rows whose hand-typed date a primary source **contradicts** by more than the tolerance, named with
    # their signed drift - so the reader can see which rows the headline denominator rests on a date that a
    # primary record does not carry. Counted, not hidden: 3 of the shipped 10 are drifted.
    drifted_dates = [{"id": item.get("id"), "drift_days": item.get("sample_date_drift_days")}
                     for item in rated_items if item.get("sample_date_verdict") == "drifted"]
    date_verification = {"path": verification["path"], "available": verification["available"],
                         "stale": verification["stale"], "reason": verification["reason"],
                         "checked_at": verification["checked_at"],
                         "rated": len(rated_ids), "counts": verdict_counts,
                         "confirmed_of_rated": verdict_counts["confirmed"]}
    return {"baseline": baseline_path,
            # The match is corpus-wide by design (see `search`). Stated instead of a window the code never applied.
            "match_scope": "corpus-wide",
            "same_event_days": SAME_EVENT_DAYS,
            "events": total, "events_rated": rated, "events_searchable": searchable,
            "sample_date_invalid": sum(1 for item in results if item.get("sample_date_invalid")),
            "sample_date_invalid_ids": [item["id"] for item in results
                                        if item.get("sample_date_invalid")],
            "sample_words_invalid": len(unsearchable),
            "sample_words_invalid_ids": [item["id"] for item in unsearchable],
            "found": len(found), "missed": searchable - len(found),
            "same_event": len(same_event),
            # Two different questions with two different answers (R20: 8/10 vs 1/10). Both are printed, and the
            # one the founder measures is `discovery_rate` - never `keyword_coverage`.
            "keyword_coverage": round(len(found) / searchable, 3) if searchable else None,
            "discovery_rate": round(len(same_event) / rated, 3) if rated else None,
            # How many of the dates that **decide** `discovery_rate` were checked against a primary source.
            "date_verification": date_verification,
            # The same rate, over only the rows whose date a primary source confirmed. A different denominator,
            # printed with its own size: on the shipped sample `discovery_rate` is 1/10 and this one is 1/5,
            # because the one same-event row (`masimo-rad97-2024`, -19 天) is one of the five confirmed ones.
            "discovery_rate_confirmed_dates": confirmed_rate,
            "confirmed_dates_rated": len(confirmed_items),
            "confirmed_dates_same_event": len(confirmed_same),
            # The latency of that numerator on its **own** denominator (`confirmed_dates_same_event`), the rows
            # whose hand-typed date a primary source confirmed **and** whose hit is the same event. Same rules as
            # `latency_median_days`: a row with no public date, no observation, or an observation before its own
            # public date has no number (`_latency_of` names which) and leaves the median; the last kind is
            # counted, not silently dropped.
            "confirmed_latency_median_days": (round(statistics.median(confirmed_latencies), 1)
                                              if confirmed_latencies else None),
            "confirmed_latency_n": len(confirmed_latencies),
            "confirmed_latency_inconsistent": confirmed_latency_inconsistent,
            # The same question again, judged against the witness record's **own** date (`witness.date`) - the
            # date a primary source actually printed - with its own denominator. Drifted rows stay in this one:
            # their witness date exists in the primary record even when the sample's hand-typed date does not.
            "discovery_rate_witness_dates": witness_rate,
            "witness_dates_rated": len(witness_items),
            "witness_dates_same_event": len(witness_same),
            # The latency of that numerator on its **own** denominator (`witness_dates_same_event`). The headline
            # `latency_median_days` is over the rows the hand-typed date called the same event - a different set
            # (HawkOne is in this one and not in that one), so one cannot answer for the other. Same rules: a row
            # with no public date, no observation, or an observation before its own public date has no number
            # (`_latency_of` names which) and leaves the median; the last kind is counted, not silently dropped.
            "witness_latency_median_days": (round(statistics.median(witness_latencies), 1)
                                            if witness_latencies else None),
            "witness_latency_n": len(witness_latencies),
            "witness_latency_inconsistent": witness_latency_inconsistent,
            # Sample rows a primary source contradicts (|drift| > SAME_EVENT_DAYS), with the signed drift.
            "sample_date_drifted": drifted_dates,
            "latency_median_days": round(statistics.median(latencies), 1) if latencies else None,
            "latency_n": len(latencies),
            # Rows carrying no latency number because their two dates contradict each other. Counted rather
            # than silently dropped: the exclusion is a data finding, not a formatting choice.
            "latency_inconsistent": sum(1 for item in results
                                        if item.get("latency_missing") == "observed_before_disclosed"),
            # The 8 above splits into two different kinds of hit, and the reader had to do the subtraction by
            # hand: `8 found = 1 this event + 7 either another event or a row with no usable date`. R20's
            # conclusion depends on which of the two the seven are (they were **another, later event**), and an
            # undated row is not a counter-example - it is an unrated row. Counted separately so neither can be
            # mistaken for the other.
            # `is False`, not `not ...`: a row with no usable sample date carries `same_event: None` and is
            # un-rated, not "another event" - counting it here would put a judging failure in the bin of findings.
            "other_event": sum(1 for item in results
                               if item["found"] and item.get("world_date")
                               and item.get("same_event") is False),
            # Rows the hand-typed date calls another event and the primary-source witness date calls the same
            # one. Both judgments are true of different dates; counted so the 「另一件事」 line cannot read as
            # "no record of this event was found" while the witness line above it counted one.
            "other_event_witness_same": sum(1 for item in results
                                            if item["found"] and item.get("world_date")
                                            and item.get("same_event") is False
                                            and item.get("witness_same_event") is True),
            "world_date_unverified": sum(1 for item in results
                                         if item["found"] and not item.get("world_date")),
            "results": results}


def _drift_text(days) -> str:
    """A signed day count for the 「样本日期与一手来源不符」 line: `"+104 天"` / `"-956 天"`, `"0 天"` bare.

    Zero carries no direction, so it prints without a sign (the same rule the result document's §五 table
    uses); a missing drift is named rather than printed as `0 天`, which would read as "it matched".
    """
    if not isinstance(days, int) or isinstance(days, bool):
        return "天数未记"
    return "0 天" if days == 0 else f"{days:+d} 天"


def _latency_text(item: dict) -> str:
    """The latency cell of a listing row: a number, or **which** clock is missing.

    Shared by the row the report shows and the `↑` line printing the row the witness date matched, so the
    witness line cannot print a latency under rules the main line does not use.
    """
    if item.get("latency_days") is None:
        reason = item.get("latency_missing")
        clash = item.get("latency_conflict")
        if reason == "observed_before_disclosed" and clash:
            return (f"时延 未核（观测 {clash['seen_date'][:10]} 早于公开日期"
                    f" {clash['disclosed_date'][:10]}）")
        if reason == "observed":
            return "时延 未核（无观测时间）"
        return "时延 未核（无公开日期）"
    return f"时延 {item['latency_days']:>8.1f} 天（{item['latency_basis']}）"


def _miss_note(item: dict) -> str:
    """The tail of a 「未发现」 line: **which** word list failed, and one example title as the evidence.

    Three situations that used to print as the same word (`_miss_reason`): both word lists match rows but never
    the same title; only the company word list matches; only the product word list matches; neither matches
    anything in the corpus. The first is a word-form/join problem we can fix; the last is a statement about
    source coverage, which is the number the founder asks for.
    """
    company_only = item.get("company_only_rows") or 0
    product_only = item.get("product_only_rows") or 0
    reason = item.get("miss_reason")
    if reason == "split_across_titles":
        note = (f" · 词表各自都命中（公司词 {company_only} 条 / 产品词 {product_only} 条），"
                f"但没有一条标题同时含两者——标题形态对不上，不是覆盖缺口")
    elif reason == "product_words_absent":
        note = (f" · 公司词命中 {company_only} 条，产品词 **0** 条"
                f"——产品在库里的写法可能不同，不是没看到这家公司")
    elif reason == "company_words_absent":
        note = (f" · 产品词命中 {product_only} 条，公司词 **0** 条"
                f"——公司名在库里的写法可能不同，不是没看到这个产品")
    elif reason == "absent_from_corpus":
        note = " · 公司词与产品词在全库都是 **0** 条——这一条是覆盖缺口，不是匹配问题"
    else:
        return ""
    examples = [text for text in (item.get("company_only_example"), item.get("product_only_example")) if text]
    if examples:
        note += "；例： " + " / ".join(text[:44] for text in examples)
    return note


def _preflight(db: str, baseline_path: str) -> str | None:
    """Say which input file is missing, instead of a traceback that hides the run behind a stack.

    Both inputs are files on disk and both were opened without a check: a missing ledger raised
    `sqlite3.OperationalError: unable to open database file` and a missing sample file raised
    `FileNotFoundError` from inside `run()`. Neither message said what the tool had been asked to read a
    ledger *for*, and the baseline one printed a path from a machine the reader was not on. The message
    must name the path **and** the knob that changes it, or the reader cannot act on it.
    """
    if not Path(baseline_path).is_file():
        return (f"样本文件不存在：{baseline_path}\n"
                f"  用 --baseline 指定，或确认仓库里的 docs/radar/RECALL_BASELINE_V0.json 在位")
    if not Path(db).is_file():
        return (f"台账不存在：{db}\n"
                f"  用 --db 指定，或设 MEDRADAR_RADAR_DIR 指向雷达数据目录"
                f"（其下应有 radar.db）。**不会**新建一个空库：空库会让 10 条全读成「未发现」。")
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--baseline", default=DEFAULT_BASELINE)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    problem = _preflight(args.db, args.baseline)
    if problem:
        print(problem, file=sys.stderr)
        return 2

    report = run(args.db, args.baseline)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    print(f"漏报基准 v0 · {report['events']} 条外部已知事件 · "
          f"全库匹配（不按时间窗口过滤）· 同一件事判定 ±{report['same_event_days']} 天")
    denominator_note = ""
    exclude_parts = []
    if report["sample_date_invalid"]:
        exclude_parts.append(f"{report['sample_date_invalid']} 条样本日期不可用")
    if report["sample_words_invalid"]:
        exclude_parts.append(f"{report['sample_words_invalid']} 条词表不可用")
    if exclude_parts:
        excluded = report["events"] - report["events_rated"]
        if len(exclude_parts) == 1:
            # One reason: `剔除 1 条样本日期不可用`, the wording the existing report already used. The count
            # is stated once, not twice (`剔除 1 条1 条样本日期不可用` was the regression this branch shipped).
            why = exclude_parts[0]
        else:
            # Two reasons, and a row can carry both - the sum of the two counts can be **larger** than the
            # number of excluded rows. State the row count once and say so when the lists overlap.
            overlap = report["sample_date_invalid"] + report["sample_words_invalid"] - excluded
            why = f"{excluded} 条（" + "、".join(exclude_parts)
            if overlap:
                why += f"，其中 {overlap} 条两者皆是"
            why += "）"
        denominator_note = (f"（分母 {report['events_rated']} = {report['events']} 条中剔除 {why}）")
    print(f"同事件发现 {report['same_event']}/{report['events_rated']}"
          f" ({(report['discovery_rate'] or 0) * 100:.1f}%)"
          f"   ← 发现率：世界日期与样本日期相差 ≤{SAME_EVENT_DAYS} 天{denominator_note}")
    # The denominator of the line above is the sample's hand-typed `date`. Saying how many of those dates a
    # primary source confirmed has to sit **with** the number, in the same run: 「同事件发现 1/10」 printed
    # identically whether every date was confirmed or none was, and three of the shipped sample's dates drift.
    date_check = report["date_verification"]
    if date_check["available"] and not date_check["stale"]:
        counts = " · ".join(f"{name} {date_check['counts'].get(name, 0)}" for name in _DATE_VERDICTS)
        print(f"日期核验（一手来源）{date_check['confirmed_of_rated']}/{date_check['rated']} confirmed"
              f"（{counts}；核于 {date_check['checked_at'] or '时间未记'}）"
              f"   ← 上一行的分母取自样本手填的 date，只有 confirmed 的行经一手公告核过；"
              f"absent 表示核验产物里没有这一行（未核）")
        # The same rate on the denominator a primary source confirmed. Printed **with its own denominator** and
        # only when there is one: the two fractions are not interchangeable, and 1/5 read as 10% is the same
        # mistake as quoting the coverage number as the discovery rate.
        if report["confirmed_dates_rated"]:
            rate = (report["discovery_rate_confirmed_dates"] or 0) * 100
            print(f"同事件发现·只算一手来源 confirmed 的日期 "
                  f"{report['confirmed_dates_same_event']}/{report['confirmed_dates_rated']} ({rate:.1f}%)"
                  f"   ← 分母 {report['confirmed_dates_rated']} = {report['events_rated']} 条 rated 里 "
                  f"date 与一手记录相差 ≤{SAME_EVENT_DAYS} 天的行；drifted / unverifiable / absent 不计入")
            # The number a reader asks for next: 「一手来源确认过日期的那些命中，我们是多久看到的」. It sits
            # on the numerator above (each taking its own row's latency) and carries its own count, because the
            # headline `同事件时延中位数` is over another set of rows (it keeps the drifted ones).
            confirmed_median = report["confirmed_latency_median_days"]
            print(f"同事件时延·一手来源 confirmed 的日期命中的行 "
                  f"{'—' if confirmed_median is None else f'{confirmed_median} 天'}"
                  f"（{report['confirmed_latency_n']} 条可计）"
                  f"   ← 只算上一行分子里的 {report['confirmed_dates_same_event']} 条命中，"
                  f"各取该行的时延；无公开日期 / 观测早于公开日期的行不报时延")
            if report["confirmed_latency_inconsistent"]:
                print(f"时延 未核 {report['confirmed_latency_inconsistent']} 条"
                      f"（一手来源 confirmed 的日期命中的行）："
                      f"这些行的首次观测时间**早于**它自己的公开日期——两个日期相矛盾，"
                      f"负时延不是发现速度，也不计入中位数")
        else:
            print(f"同事件发现·只算一手来源 confirmed 的日期 —"
                  f"（没有一行 confirmed，这个分母是空的：一手来源没有确认过任何一个样本日期）")
        if report["sample_date_drifted"]:
            parts = " · ".join(f"{row['id']} {_drift_text(row.get('drift_days'))}"
                               for row in report["sample_date_drifted"])
            print(f"样本日期与一手来源不符 {len(report['sample_date_drifted'])} 条（{parts}）"
                  f"   ← 这些行的 date 一手记录里没有；它们仍留在上面全样本的分母里，"
                  f"只在「confirmed 的日期」那一行剔除")
        # The third fraction: judged on the **witness record's own date** (`witness.date`), the date a primary
        # source actually printed. Its own denominator again - drifted rows are **in** this one (their witness
        # date exists in the primary record), unverifiable rows (no witness) are out. Never presented as a
        # replacement for the headline rate; the three fractions answer three different questions.
        if report["witness_dates_rated"]:
            rate = (report["discovery_rate_witness_dates"] or 0) * 100
            print(f"同事件发现·只算一手来源见证记录的日期 "
                  f"{report['witness_dates_same_event']}/{report['witness_dates_rated']} ({rate:.1f}%)"
                  f"   ← 分母 {report['witness_dates_rated']} = {report['events_searchable']} 条可检索里"
                  f"一手核验带 witness.date 的行；命中行世界日期与该日期相差 ≤{SAME_EVENT_DAYS} 天即算同一件事；"
                  f"没有见证记录（unverifiable）的行不计入")
            # The number a reader asks for next: 「一手来源那天打印的那些记录，我们是多久看到的」. It sits on
            # the numerator above (`witness_dates_same_event` rows, each taking the latency of its `↑` row) and
            # carries its own count, because the headline `同事件时延中位数` is over another set of rows.
            witness_median = report["witness_latency_median_days"]
            print(f"同事件时延·一手见证日期命中的行 "
                  f"{'—' if witness_median is None else f'{witness_median} 天'}"
                  f"（{report['witness_latency_n']} 条可计）"
                  f"   ← 只算上一行分子里的 {report['witness_dates_same_event']} 条命中，"
                  f"各取 ↑ 行的时延；无公开日期 / 观测早于公开日期的行不报时延")
            if report["witness_latency_inconsistent"]:
                print(f"时延 未核 {report['witness_latency_inconsistent']} 条（一手见证日期命中的行）："
                      f"这些行的首次观测时间**早于**它自己的公开日期——两个日期相矛盾，"
                      f"负时延不是发现速度，也不计入中位数")
        else:
            print(f"同事件发现·只算一手来源见证记录的日期 —"
                  f"（核验产物里没有一行带日期的见证记录，这个分母是空的）")
    else:
        state = "已过期" if date_check["stale"] else "不可用"
        print(f"日期核验（一手来源）{state}：{date_check['reason']}"
              f"   ← 上一行的分母取自样本手填的 date，**没有**经一手来源核过")
    coverage_note = ""
    if report["sample_words_invalid"]:
        coverage_note = (f"（分母 {report['events_searchable']} = {report['events']} 条中剔除 "
                         f"{report['sample_words_invalid']} 条词表不可用——无法检索）")
    print(f"关键词覆盖 {report['found']}/{report['events_searchable']}"
          f" ({(report['keyword_coverage'] or 0) * 100:.1f}%)"
          f"   ← 只是「同公司 ∩ 同产品」出现在标题里，**不是**发现了同一件事{coverage_note}")
    # Printed only when the kind occurs. Two existing tests read a one-row ledger and assert the report does
    # **not** say 「另一件事」/「世界日期未核」 for a row that is neither - a zero count printed on every run would
    # put those words on the screen for a row the tool does rate, which is the same mistake in reverse.
    kinds = []
    if report["other_event"]:
        kinds.append(f"另一件事 {report['other_event']} 条（有世界日期但不在 ±{SAME_EVENT_DAYS} 天内，"
                     f"同公司同类产品的**另一次**事件）")
    if report["world_date_unverified"]:
        kinds.append(f"世界日期未核 {report['world_date_unverified']} 条"
                     f"（行里没有可用日期，判不了是不是同一件事——不是没发现）")
    if report.get("other_event_witness_same"):
        # Not a fourth judgement: the same rows, read against the date a primary source printed. Without this
        # note 「另一件事」 reads as "the corpus has no record of this event" while the witness line counts one.
        kinds.append(f"其中 {report['other_event_witness_same']} 条按一手见证记录的日期是同一件事"
                     f"（样本手填的 date 把他们算成另一件事；命中行走见下方 ↑ 行）")
    if kinds:
        print("其中：" + " · ".join(kinds))
    if report["sample_date_invalid"]:
        # 「仍计入关键词覆盖」 is true of a broken **date** alone, because the search never reads the date. A row
        # whose word lists are also unusable leaves that denominator too, so the sentence must not claim it stays.
        both_unusable = (report["sample_date_invalid"] + report["sample_words_invalid"]
                         - (report["events"] - report["events_rated"]))
        if both_unusable:
            coverage_clause = (f"其中 {report['sample_date_invalid'] - both_unusable} 条仍计入关键词覆盖"
                               f"（另有 {both_unusable} 条词表也不可检索，两项都不计）")
        else:
            coverage_clause = "仍计入关键词覆盖"
        print(f"样本日期不可用 {report['sample_date_invalid']} 条"
              f"（{', '.join(report['sample_date_invalid_ids'])}）——这些行的 date 不是日期，"
              f"既不能算「同一件事」也不能算「另一件事」，**不计入发现率分母**，{coverage_clause}")
    if report["sample_words_invalid"]:
        print(f"样本词表不可用 {report['sample_words_invalid']} 条"
              f"（{', '.join(str(i) for i in report['sample_words_invalid_ids'])}）——这些行的 "
              f"company_any / product_any 不是可检索的词表，既不算发现也不算漏报，"
              f"**不计入任何分母**")
    median = report["latency_median_days"]
    print(f"同事件时延中位数 {'—' if median is None else f'{median} 天'}（{report['latency_n']} 条可计）"
          f"   ← 披露日 → 首次观测日；无公开日期的行不报时延")
    if report["latency_inconsistent"]:
        print(f"时延 未核 {report['latency_inconsistent']} 条：这些行的首次观测时间**早于**它自己的公开日期——"
              f"两个日期相矛盾，负时延不是发现速度，也不计入中位数")
    print(f"未发现 {report['missed']}")
    for item in report["results"]:
        if item.get("sample_words_invalid"):
            problem = item.get("sample_words_problem") or {}
            print(f"  ✗ {str(item.get('id')):<26} 无法检索 · {problem.get('field')} 为 "
                  f"{problem.get('problem')}（样本行的问题，既不算发现也不算漏报，不计入分母）")
        elif item["found"]:
            best = item["best"]
            if item.get("sample_date_invalid"):
                agrees = "样本日期不可用"
            elif item.get("same_event"):
                agrees = "同一件事"
            elif item.get("world_date"):
                agrees = "另一件事"
            else:
                agrees = "世界日期未核"
            world = item.get("world_date") or "—"
            print(f"  ✓ {item['id']:<26} {best['kind']:<11} {best['source']:<20} "
                  f"世界日期 {world:<10} {_latency_text(item)} · {agrees} · "
                  f"{_matched_words_text(item, best)} · {best['title'][:36]}")
            # The row the witness-date numerator rests on. Without it a drifted row printed the sample-date
            # nearest row (`另一件事`) and nothing behind 「只算一手来源见证记录的日期 1/1」.
            witness_best = item.get("witness_best")
            if witness_best:
                print(f"    ↑ 一手见证日期 {item.get('witness_date')}：同一件事 · "
                      f"{str(witness_best.get('kind') or ''):<11} "
                      f"{str(witness_best.get('source') or ''):<20} "
                      f"世界日期 {str(witness_best.get('world_date') or '—'):<10} "
                      f"{_latency_text(witness_best)} · "
                      f"{_matched_words_text(item, witness_best)} · "
                      f"{str(witness_best.get('title') or '')[:36]}")
        elif item.get("sample_date_invalid"):
            print(f"  ✗ {item['id']:<26} 未发现 · 样本日期不可用（这条未计入发现率分母）"
                  f"{_miss_note(item)}")
        else:
            print(f"  ✗ {item['id']:<26} 未发现{_miss_note(item)}")
    print("\n「未发现」是覆盖面的陈述，不是错误；要把它变成漏报率，需要逐条核一手来源并配人工标注。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
