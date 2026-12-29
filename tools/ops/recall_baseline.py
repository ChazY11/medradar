#!/usr/bin/env python3
"""漏报基准 v0：拿 10 条**外部已知**的行业事件，问一个只能回答「有/没有」的问题。

**它不测准确率，只测发现。** 每条事件先用 company 与 product 两组词在**全库**里找（不按时间窗口过滤），
命中就记下 `first_observed_at` 与该条记录**自己的公开日期**之差（披露 → 发现的时延）；没命中就是「未发现」，
并写出是公司词还是产品词没有命中。**未发现不是错误**——它是一条关于覆盖面的陈述。

两个数必须分开念（EVOLUTION-002 R20 实测 8/10 vs 1/10）：
  · `discovery_rate` —— 世界日期与样本日期相差 ≤ `SAME_EVENT_DAYS` 天，**是同一件事**；
  · `keyword_coverage` —— 只看「同公司 ∩ 同产品」出现在标题里，**不是**同一件事。两个词必须真的各命中一次：
    样本里与公司词**同一个词**的产品词（`medtronic-minimed780g-2023` 的 `MiniMed`）只算公司命中，
    否则公司名自己就把两边凑齐了；被这样收窄的行数与被丢掉的词会印出来。

时延只在两个日期不自相矛盾时才报：没有公开日期、没有观测时间，或观测时间早于公开日期，都写「时延 未核」
并给出原因，`latency_days` 为 `null`（负数不是发现速度）。日期不带时间或时区时按 **UTC** 解析。
样本自己的一行写坏了（`date` 不是日期、`company_any`/`product_any` 不是可检索词表）不会中断整轮：
该行从相应分母中剔除并印出 id。

**样本日期已经核过一手来源，判定就贴在那一行上。** 「我们发现了吗」是 A 级（可查库复现）；「这件事发生在
那个日期」原本是 C 级（`RECALL_BASELINE_V0.json` 由公开知识整理）。`tools/ops/recall_baseline_verify.py` 现在逐行
把样本日期拿去问 openFDA，产物落在 `docs/radar/RECALL_BASELINE_V0_VERIFICATION.json`
（2026-12-22：日期一致 5 · 漂移 3 · 来源答不了 2）。本工具把这些判定**贴回对应的样本行**，命中与未命中都贴：
`ge-carescape-2023` 的日期与最近的一手记录差 **−261 天**，那一行印的「另一件事」说的是**样本日期**，不是我们的覆盖。

**只在产物仍关于这份样本时才贴**：产物的 sha256 与磁盘上的样本不符，就一条都不贴并印出「已过期」——否则
旧判定会盖在新样本上，正是这层核验要防的错误。判定只关于**样本日期**，不关于我们有没有发现。

只读。用法：

    python tools/ops/recall_baseline.py --baseline docs/radar/RECALL_BASELINE_V0.json
    python tools/ops/recall_baseline.py --baseline … --json
    python tools/ops/recall_baseline.py --verification docs/radar/RECALL_BASELINE_V0_VERIFICATION.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"
DEFAULT_BASELINE = "/srv/medradar/radar/app/docs/radar/RECALL_BASELINE_V0.json"

#: How close the world's own date has to be before a hit counts as **this** event.
#: EVOLUTION-002 R20 measured the difference this threshold makes: keyword coverage 8/10, same event 1/10.
SAME_EVENT_DAYS = 90

#: The primary-source date verification of the sample (`recall_baseline_verify.py` writes it) sits next to the
#: sample with this suffix: it is a statement **about that sample file**, so the two travel together.
VERIFICATION_SUFFIX = "_VERIFICATION.json"


def _ro(db: str) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def _moment(text: str) -> datetime:
    """A row's own timestamp, as UTC. A naive value (date only, or no offset) is **UTC**, never local.

    Measured 2026-12-19 on TZ=Asia/Shanghai: `published_at="2024-02-20"` became 2024-02-19T16:00Z, so a 1.0-day
    latency printed 1.3 天. The machine's timezone must not be inside the number.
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


def _nearest_date(dates, sample: datetime | None) -> tuple[datetime | None, str | None]:
    """Which of a row's own dates is nearest `sample`, and the column it came from - what "same event" uses.

    **A recall carries two dates and they can be months apart**: `event_at` is when it happened (FDA
    `event_date_initiated`), `published_at` when the regulator posted it (`event_date_posted`).
    `docs/DATA_STRATEGY.md` §2d measured 2026-09-26 vs 2026-12-02 on the live endpoint - 67 days, and wrote
    「两者可以差几个月」. Judging「同一件事」on `event_at` alone, measured on a synthetic ledger 2026-12-21: a
    recall initiated 2023-11-01, posted 2024-05-01, first observed 2024-05-03 against a 2024-05-01 sample printed
    `same_event False` / `discovery_rate 0.0` / `另一件事 1` **and** `时延 2.0 天（published_at→first_observed_at）`
    on the same line - the verdict and the clock disagreed about which date defines the event, and an event we
    had discovered was counted as a miss. The verdict is now 「任一自己的日期落在 ±90 天内」, and the nearest of
    them is the date printed.

    A malformed value is **skipped**, not kept: a non-empty non-date string used to be kept as the world date, so
    the row read `世界日期未核` in one column while its latency was computed from `published_at` in the next. The
    declared rule says 「缺失或格式不对时退回」. No usable date returns `(None, None)`; with no sample date the
    first usable date is used, in the declared order, as before.
    """
    nearest: datetime | None = None
    nearest_basis: str | None = None
    for basis, raw in dates:
        moment = _parse_or_none(raw)
        if moment is None:
            continue
        if nearest is None or (sample is not None
                               and abs((moment - sample).total_seconds())
                               < abs((nearest - sample).total_seconds())):
            nearest, nearest_basis = moment, basis
        if sample is None:
            break  # no sample date: the first usable date, in the declared order
    return nearest, nearest_basis


def _sample_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sample_verification(baseline_path: str, verification_path: str | None = None) -> dict:
    """What a primary source said about each **sample date** - attached only while it is about this sample.

    The discovery rate's denominator is the hand-typed `date` in each sample row. `recall_baseline_verify.py`
    asked openFDA about every row and its 2026-12-22 artifact returned **5 confirmed / 3 drifted / 2
    unverifiable**: `ge-carescape-2023` is -261 days from the nearest primary record and `medtronic-hawkone-2024`
    is -956. For those rows 「另一件事」 judges the **sample date**, not our coverage - and until now the report
    printed that verdict with no sign that the date it rests on disagrees with the regulator's own record.

    **Matching sha256 or nothing.** A verification written before the sample was edited is a statement about the
    **old** sample; labelling today's rows with its verdicts would launder exactly the error this is meant to
    expose, so a mismatch attaches no verdicts and says so (`stale`). No artifact at all is also fine: the report
    then behaves exactly as before.
    """
    path = (Path(verification_path) if verification_path
            else Path(baseline_path).with_name(Path(baseline_path).stem + VERIFICATION_SUFFIX))
    out: dict = {"artifact": None, "checked_at": None, "counts": {}, "verdicts": {},
                 "stale": False, "sample_sha256": None}
    if not path.is_file():
        return out
    out["artifact"] = str(path)
    try:
        artifact = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        out["unusable"] = f"{type(exc).__name__}: {exc}"
        return out
    if not isinstance(artifact, dict):
        out["unusable"] = f"top level is {type(artifact).__name__}, not an object"
        return out
    out["sample_sha256"] = _sample_sha256(baseline_path)
    declared = (artifact.get("sample") or {}).get("sha256")
    if declared != out["sample_sha256"]:
        out["stale"] = True
        out["declared_sha256"] = declared
        return out
    verdicts: dict[str, dict] = {}
    for row in artifact.get("events") or []:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        witness = row.get("witness")
        verdicts[str(row["id"])] = {
            "verdict": row.get("verdict"),
            "drift_days": row.get("drift_days"),
            "record_id": witness.get("record_id") if isinstance(witness, dict) else None,
            "source": row.get("source"),
        }
    out["checked_at"] = artifact.get("checked_at")
    out["counts"] = artifact.get("summary") or {}
    out["verdicts"] = verdicts
    return out


def _matched_words(title: str, company_any: list[str],
                   product_any: list[str]) -> tuple[str | None, str | None]:
    """Which word of each list `title` contains - the evidence behind a hit, not only a True.

    A hit is now printed with the two words that earned it. R20 read `edwards-pascal-2022` as 命中 while the
    word that made it a hit was `mitral`, which is in every mitral-valve title, not the PASCAL system: without
    the words on the line the reader cannot tell a product match from a category match. First match in the
    declared order, so the output is deterministic.
    """
    lowered = (title or "").lower()
    company = next((word for word in company_any if word.lower() in lowered), None)
    product = next((word for word in product_any if word.lower() in lowered), None)
    return company, product


def _shared_words(event: dict) -> list[str]:
    """Product words this row **also** lists as company words (case-insensitive), in declared order.

    A word on both sides testifies to neither: 「同公司 ∩ 同产品」 was satisfied by the company name itself. In the
    shipped sample `medtronic-minimed780g-2023` lists `MiniMed` as a company word *and* as a product word, and
    R20's hit on 「MiniMed 620G 召回」 (`docs/radar/RECALL_BASELINE_V0_RESULT.md`, 另一件事) was made by that brand
    word alone - the product word `780G` never appeared in the title.

    Returned rather than dropped quietly: narrowing a search without saying so is a hidden change to the number,
    so `run()` counts these rows and `main()` prints their ids and the words.
    """
    company = event.get("company_any")
    product = event.get("product_any")
    if not isinstance(company, (list, tuple)) or not isinstance(product, (list, tuple)):
        return []
    company_words = {word.casefold() for word in company if isinstance(word, str)}
    return [word for word in product if isinstance(word, str) and word.casefold() in company_words]


def _word_lists(event: dict) -> tuple[list[str], list[str], dict | None]:
    """The sample row's two word lists, or **why they cannot be used to search**.

    A bare string was iterated character by character, a blank word matched every title, an int raised and ended
    the run, `[]` was reported as `product_words_absent`, and a missing key raised `KeyError` for all ten rows.
    All five are one condition: the row cannot be **searched** - neither found nor missed. It leaves both
    denominators, counted with its id and the field/problem, like an unusable sample `date`.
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
    company, product = lists
    # A word on both sides counts for the **company** side only (see `_shared_words`). A row left with no
    # product word cannot be searched at all - the same condition as an empty product list - so it leaves both
    # denominators with its id and the problem on screen instead of being reported as a coverage gap.
    dropped = {word.casefold() for word in _shared_words(event)}
    if dropped:
        product = [word for word in product if word.casefold() not in dropped]
        if not product:
            return [], [], {"field": "product_any", "problem": "only_company_words"}
    return company, product, None


def _miss_reason(company_only: int, product_only: int) -> str:
    """Why nothing matched - situations 「未发现」 used to print as one word.

    Counted in the same pass that reads every row: a source we do not cover vs a title whose shape the two word
    lists cannot join (R20's two misses were the latter, `docs/radar/RECALL_BASELINE_V0_RESULT.md` §三).
    """
    if company_only and product_only:
        return "split_across_titles"
    if company_only:
        return "product_words_absent"
    if product_only:
        return "company_words_absent"
    return "absent_from_corpus"


def search(connection: sqlite3.Connection, event: dict) -> dict:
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

    def _tally(title: str) -> tuple[str, str] | None:
        """The two words that matched `title`, or None - and then count the side that matched, with one example."""
        nonlocal company_only, product_only, company_example, product_example
        company, product = _matched_words(title, company_any, product_any)
        if company is not None and product is not None:
            return company, product
        if company is not None:
            company_only += 1
            company_example = company_example or (title or "")[:120]
        elif product is not None:
            product_only += 1
            product_example = product_example or (title or "")[:120]
        return None

    for row in connection.execute(
            "SELECT observation_id, source, title, first_observed_at, event_at, published_at"
            " FROM observation ORDER BY first_observed_at"):
        record = dict(row)
        words = _tally(record["title"])
        if words:
            record["matched_company"], record["matched_product"] = words
            hits.append(record)

    # Disclosure for an intel event is `source_published_at`, not `event_date` (which is when it happened);
    # `medradar/radar/latency.py` already reads `source_published_at or event_date`. The column is asked for by
    # name because slim fixtures build an `intel_event` without it (same guard as `medradar/radar/api.py`).
    event_columns = {str(row[1]) for row in connection.execute("PRAGMA table_info(intel_event)")}
    published = ("source_published_at" if "source_published_at" in event_columns
                 else "NULL AS source_published_at")
    event_hits: list[dict] = []
    for row in connection.execute(
            f"SELECT event_id, event_type, title, first_detected_at, event_date, {published}"
            " FROM intel_event ORDER BY first_detected_at"):
        record = dict(row)
        words = _tally(record["title"])
        if words:
            record["matched_company"], record["matched_product"] = words
            event_hits.append(record)

    candidates: list[dict] = []
    for hit in hits:
        # `world_dates` decides "same event" and `disclosed` is when it became public, so a malformed
        # `published_at` falls back to `event_at` instead of blanking the latency. They are **both** of the
        # row's own dates, because a recall can carry one months before the other (see `_nearest_date`).
        candidates.append({"kind": "observation", "source": hit["source"], "title": hit["title"][:120],
                           "matched_company": hit.get("matched_company"),
                           "matched_product": hit.get("matched_product"),
                           "seen_at": hit["first_observed_at"], "id": hit["observation_id"],
                           "world_dates": (("event_at", hit.get("event_at")),
                                           ("published_at", hit.get("published_at"))),
                           "disclosed": (("published_at", hit.get("published_at")),
                                         ("event_at", hit.get("event_at"))),
                           "seen_basis": "first_observed_at"})
    for hit in event_hits:
        candidates.append({"kind": "event", "source": hit["event_type"], "title": hit["title"][:120],
                           "matched_company": hit.get("matched_company"),
                           "matched_product": hit.get("matched_product"),
                           "seen_at": hit["first_detected_at"], "id": hit["event_id"],
                           "world_dates": (("event_date", hit.get("event_date")),
                                           ("source_published_at", hit.get("source_published_at"))),
                           "disclosed": (("source_published_at", hit.get("source_published_at")),
                                         ("event_date", hit.get("event_date"))),
                           "seen_basis": "first_detected_at"})

    if not candidates:
        return {"id": event["id"], "found": False, "sample_date_invalid": date is None,
                "sample_words_invalid": False, "sample_words_problem": None,
                # `company_only_rows` / `product_only_rows` count rows satisfying **one** word list; both
                # nonzero means split across titles (a shape problem), both zero means a coverage gap.
                "miss_reason": _miss_reason(company_only, product_only),
                "company_only_rows": company_only,
                "product_only_rows": product_only,
                # One example title in scan order, so the reader sees the shape that failed to join.
                "company_only_example": company_example,
                "product_only_example": product_example,
                "reason": "no observation or event title matched company ∩ product anywhere in the corpus"}

    def _nearest(item: dict) -> tuple[datetime | None, str | None]:
        """Which of a candidate's own dates is nearest the sample date, and which column it came from."""
        return _nearest_date(item.get("world_dates", ()), date)

    def _rank(item: dict) -> tuple[int, float]:
        """A candidate the world dates outranks one it does not (an undated row used to score distance 0)."""
        world, _basis = _nearest(item)
        if world is None:
            return (1, 0.0)
        if date is None:
            # No sample date to measure against: earliest dated row, deterministic.
            return (0, world.timestamp())
        return (0, abs((world - date).total_seconds()))

    best = min(candidates, key=_rank)
    world, world_basis = _nearest(best)
    # `None` when the sample's own date is unusable: not judged, which is neither "this event" nor "another".
    # **Either** of the row's own dates puts it inside the window: a recall initiated 2023-11-01 and posted
    # 2024-05-01 is the 2024-05-01 event, and judging on `event_at` alone counted that discovered recall as
    # 「另一件事」 while the same line printed its 2.0-day latency measured from `published_at`.
    judged = [moment for _basis, raw in best.get("world_dates", ())
              if (moment := _parse_or_none(raw)) is not None]
    same_event = None if date is None else any(
        abs((moment - date).total_seconds()) <= SAME_EVENT_DAYS * 86400 for moment in judged)

    # Disclosure → discovery, from this row's own public date. No public date, no latency: printing one against
    # the sample's date is how a row labelled 「世界日期未核」 carried a confident number.
    disclosed = disclosed_basis = None
    for basis_name, raw in best.get("disclosed", ()):
        disclosed = _parse_or_none(raw)
        if disclosed is not None:
            disclosed_basis = basis_name
            break
    seen = _parse_or_none(best.get("seen_at"))
    latency = conflict = None
    if disclosed is None:
        missing = "disclosed"
    elif seen is None:
        missing = "observed"
    elif seen < disclosed:
        # Observed before its own publication date: the dates contradict each other, and a negative number is a
        # data problem, not a discovery speed (it once entered the median as the fastest row). No number.
        missing = "observed_before_disclosed"
        conflict = {"disclosed_date": disclosed.strftime("%Y-%m-%d %H:%M UTC"),
                    "seen_date": seen.strftime("%Y-%m-%d %H:%M UTC"),
                    "disclosed_basis": disclosed_basis, "seen_basis": best.get("seen_basis")}
    else:
        missing = None
        latency = round((seen - disclosed).total_seconds() / 86400, 1)
    # `world_date` is the *parsed* date (or None): a malformed `event_at` must read as "not verified",
    # not be passed to the report as a raw string that then prints as 「另一件事」.
    return {"id": event["id"], "found": True, "best": best,
            "sample_date_invalid": date is None,
            "sample_words_invalid": False, "sample_words_problem": None,
            "world_date": world.strftime("%Y-%m-%d") if world is not None else None,
            "world_basis": world_basis,
            "latency_days": latency,
            "latency_missing": missing,
            "latency_conflict": conflict,
            "latency_basis": (f"{disclosed_basis}→{best.get('seen_basis')}"
                              if latency is not None else None),
            "observations": len(hits), "events": len(event_hits),
            # Which word of each list this hit was made by, so 「同产品」 can be read off the output.
            "matched_company": best.get("matched_company"),
            "matched_product": best.get("matched_product"),
            "same_event": same_event,
            "date_agrees_with_world": same_event}


def run(db: str, baseline_path: str, verification_path: str | None = None) -> dict:
    baseline = json.loads(Path(baseline_path).read_text(encoding="utf-8"))
    connection = _ro(db)
    try:
        results = [search(connection, event) for event in baseline["events"]]
    finally:
        connection.close()
    verification = _sample_verification(baseline_path, verification_path)
    verdicts = verification.pop("verdicts", {})
    for item in results:
        # The verdict is about the **sample row's date**, not about our coverage, so it travels with the row in
        # both directions: 「另一件事」 on a row whose sample date is 261 days off the primary record is saying
        # 「我们判错了」, not 「我们漏了」 - and nothing in the row itself said which of the two it was.
        item["verification"] = verdicts.get(str(item.get("id")))
    verification["attached"] = sum(1 for item in results if item["verification"])
    found = [item for item in results if item["found"]]
    same_event = [item for item in results if item.get("same_event")]
    latencies = [item["latency_days"] for item in same_event if item.get("latency_days") is not None]
    total = len(results)
    # A row whose `date` is not a date cannot be judged same-event-or-not: out of the discovery-rate denominator
    # (and counted with its id), but still in keyword coverage because the search never reads the date. A row
    # whose word lists cannot be searched leaves **both** denominators (`events_rated`, `events_searchable`).
    unsearchable = [item for item in results if item.get("sample_words_invalid")]
    searchable = total - len(unsearchable)
    unrated = [item for item in results
               if item.get("sample_date_invalid") or item.get("sample_words_invalid")]
    rated = total - len(unrated)
    shared = {}
    for event in baseline["events"]:
        if isinstance(event, dict):
            words = _shared_words(event)
            if words:
                shared[str(event.get("id"))] = words
    return {"baseline": baseline_path,
            # What a primary source said about each **sample date**, attached only while the artifact's sha256
            # still matches the sample on disk (`_sample_verification`).
            "sample_verification": verification,
            # The match is corpus-wide by design (see `search`). Stated instead of a window the code never applied.
            "match_scope": "corpus-wide",
            "same_event_days": SAME_EVENT_DAYS,
            "events": total, "events_rated": rated, "events_searchable": searchable,
            "sample_date_invalid": sum(1 for item in results if item.get("sample_date_invalid")),
            "sample_date_invalid_ids": [item["id"] for item in results
                                        if item.get("sample_date_invalid")],
            "sample_words_invalid": len(unsearchable),
            "sample_words_invalid_ids": [item["id"] for item in unsearchable],
            # Sample rows whose product word is also a company word: that word no longer counts as the product
            # hit (`_word_lists`), so which rows were narrowed - and by which word - is a printed fact.
            "shared_word_rows": len(shared),
            "shared_product_words": shared,
            "found": len(found), "missed": searchable - len(found),
            "same_event": len(same_event),
            # Two different questions with two different answers (R20: 8/10 vs 1/10). Both are printed, and the
            # one the founder measures is `discovery_rate` - never `keyword_coverage`.
            "keyword_coverage": round(len(found) / searchable, 3) if searchable else None,
            "discovery_rate": round(len(same_event) / rated, 3) if rated else None,
            "latency_median_days": round(statistics.median(latencies), 1) if latencies else None,
            "latency_n": len(latencies),
            # Rows carrying no latency number because their two dates contradict each other. Counted rather
            # than silently dropped: the exclusion is a data finding, not a formatting choice.
            "latency_inconsistent": sum(1 for item in results
                                        if item.get("latency_missing") == "observed_before_disclosed"),
            # `is False` not `not ...`: a row with no usable sample date carries `same_event: None` and is
            # un-rated, not "another event" - counting it here would put a judging failure among the findings.
            "other_event": sum(1 for item in results
                               if item["found"] and item.get("world_date")
                               and item.get("same_event") is False),
            "world_date_unverified": sum(1 for item in results
                                         if item["found"] and not item.get("world_date")),
            "results": results}


def _verification_note(item: dict) -> str:
    """What the primary source said about this row's **sample date** - empty when no verdict is attached.

    Printed on every row that has one, hit or miss: a drifted date changes how the row's verdict reads whether
    the corpus found it or not.
    """
    verdict = item.get("verification")
    if not verdict:
        return ""
    name = verdict.get("verdict")
    drift = verdict.get("drift_days")
    record = verdict.get("record_id")
    if name == "drifted" and drift is not None:
        witness = f"，记录 {record}" if record else ""
        return f" · 一手来源 样本日期漂移 {drift:+d} 天{witness}"
    if name == "confirmed":
        return f" · 一手来源 样本日期吻合（记录 {record}）" if record else " · 一手来源 样本日期吻合"
    if name == "unverifiable":
        return " · 一手来源 未核（样本行没有声明一手来源）"
    if name == "not_found":
        return " · 一手来源 查询 0 条命中（可能字段名写错）"
    if name == "error":
        return " · 一手来源 取数失败（这次没有答案）"
    return f" · 一手来源 {name}"


def _miss_note(item: dict) -> str:
    """The tail of a 「未发现」 line: **which** word list failed, and one example title as evidence.

    `_miss_reason` separates a title-shape problem (fixable) from a source-coverage gap (a statement about the
    sources, which is the number the founder asks for).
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--baseline", default=DEFAULT_BASELINE)
    parser.add_argument("--verification", default=None,
                        help="一手来源核验产物；默认取样本旁边的 <样本名>_VERIFICATION.json")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = run(args.db, args.baseline, args.verification)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    print(f"漏报基准 v0 · {report['events']} 条外部已知事件 · "
          f"全库匹配（不按时间窗口过滤）· 同一件事判定 ±{report['same_event_days']} 天")
    verification = report["sample_verification"]
    if verification.get("unusable"):
        print(f"一手来源核验产物不可用（{verification['artifact']}）：{verification['unusable']}——"
              f"本次报告不贴任何日期判定")
    elif verification.get("stale"):
        print(f"一手来源核验**已过期**（{verification['artifact']}）——"
              f"产物记的是 sha {(verification.get('declared_sha256') or '—')[:12]}，"
              f"样本现在是 {(verification.get('sample_sha256') or '—')[:12]}："
              f"它说的是**旧**样本，本次不贴任何日期判定；重跑 "
              f"python tools/ops/recall_baseline_verify.py")
    elif verification.get("artifact"):
        counts = verification.get("counts") or {}
        parts = [f"{name} {counts.get(name, 0)}" for name in
                 ("confirmed", "drifted", "unverifiable", "not_found", "error")]
        print(f"一手来源核验（{verification.get('checked_at') or '时间未记'}）"
              f"已贴到 {verification['attached']}/{report['events']} 条样本行："
              + " · ".join(parts)
              + "   ← 判定只关于**样本日期**与一手记录是否吻合，不关于我们有没有发现")
    denominator_note = ""
    exclude_parts = []
    if report["sample_date_invalid"]:
        exclude_parts.append(f"{report['sample_date_invalid']} 条样本日期不可用")
    if report["sample_words_invalid"]:
        exclude_parts.append(f"{report['sample_words_invalid']} 条词表不可用")
    if exclude_parts:
        excluded = report["events"] - report["events_rated"]
        if len(exclude_parts) == 1:
            why = exclude_parts[0]
        else:
            # A row can carry both reasons: the sum of counts can exceed the number of excluded rows.
            overlap = report["sample_date_invalid"] + report["sample_words_invalid"] - excluded
            why = f"{excluded} 条（" + "、".join(exclude_parts)
            if overlap:
                why += f"，其中 {overlap} 条两者皆是"
            why += "）"
        denominator_note = (f"（分母 {report['events_rated']} = {report['events']} 条中剔除 {why}）")
    print(f"同事件发现 {report['same_event']}/{report['events_rated']}"
          f" ({(report['discovery_rate'] or 0) * 100:.1f}%)"
          f"   ← 发现率：世界日期与样本日期相差 ≤{SAME_EVENT_DAYS} 天{denominator_note}")
    coverage_note = ""
    if report["sample_words_invalid"]:
        coverage_note = (f"（分母 {report['events_searchable']} = {report['events']} 条中剔除 "
                         f"{report['sample_words_invalid']} 条词表不可用——无法检索）")
    print(f"关键词覆盖 {report['found']}/{report['events_searchable']}"
          f" ({(report['keyword_coverage'] or 0) * 100:.1f}%)"
          f"   ← 只是「同公司 ∩ 同产品」出现在标题里，**不是**发现了同一件事{coverage_note}")
    if report.get("shared_word_rows"):
        detail = "、".join(f"{eid}: {'/'.join(words)}"
                           for eid, words in report["shared_product_words"].items())
        print(f"产品词与公司词重叠 {report['shared_word_rows']} 条（{detail}）——重叠的那个词只算公司命中，"
              f"不算产品命中：否则公司名自己就把「同公司 ∩ 同产品」凑齐了")
    # Printed only when the kind occurs: a zero count would put 「另一件事」/「世界日期未核」 on the screen for a
    # row the tool does rate.
    kinds = []
    if report["other_event"]:
        kinds.append(f"另一件事 {report['other_event']} 条（有世界日期但不在 ±{SAME_EVENT_DAYS} 天内，"
                     f"同公司同类产品的**另一次**事件）")
    if report["world_date_unverified"]:
        kinds.append(f"世界日期未核 {report['world_date_unverified']} 条"
                     f"（行里没有可用日期，判不了是不是同一件事——不是没发现）")
    if kinds:
        print("其中：" + " · ".join(kinds))
    if report["sample_date_invalid"]:
        # 「仍计入关键词覆盖」 is true of a broken **date** alone; a row whose word lists are unusable leaves too.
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
            if item.get("world_basis"):
                world = f"{world}（{item['world_basis']}）"
            if item.get("latency_days") is None:
                reason = item.get("latency_missing")
                clash = item.get("latency_conflict")
                if reason == "observed_before_disclosed" and clash:
                    late = (f"时延 未核（观测 {clash['seen_date'][:10]} 早于公开日期"
                            f" {clash['disclosed_date'][:10]}）")
                elif reason == "observed":
                    late = "时延 未核（无观测时间）"
                else:
                    late = "时延 未核（无公开日期）"
            else:
                late = f"时延 {item['latency_days']:>8.1f} 天（{item['latency_basis']}）"
            words = ""
            if item.get("matched_company") and item.get("matched_product"):
                words = f" · 词 {item['matched_company']} ∩ {item['matched_product']}"
            print(f"  ✓ {item['id']:<26} {best['kind']:<11} {best['source']:<20} "
                  f"世界日期 {world:<10} {late} · {agrees}{words}{_verification_note(item)}"
                  f" · {best['title'][:36]}")
        elif item.get("sample_date_invalid"):
            print(f"  ✗ {item['id']:<26} 未发现 · 样本日期不可用（这条未计入发现率分母）"
                  f"{_miss_note(item)}{_verification_note(item)}")
        else:
            print(f"  ✗ {item['id']:<26} 未发现{_miss_note(item)}{_verification_note(item)}")
    print("\n「未发现」是覆盖面的陈述，不是错误；要把它变成漏报率，需要逐条核一手来源并配人工标注。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
