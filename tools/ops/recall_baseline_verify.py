#!/usr/bin/env python3
"""漏报基准 v0 的**一手来源核验**：把样本行里那个手填的日期，拿去和监管方记录对一遍。

`docs/radar/RECALL_BASELINE_V0.json` 自己写着 **C 级证据**——「日期与表述由本会话凭公开知识整理，**没有逐条
回到一手公告核对原文**」。所以那个文件能回答「我们库里有没有它」（A 级，可直接查库复现），却回答不了「这件
事确实发生在那个日期」。而这个日期不是装饰：`recall_baseline.py` 用它与库里的世界日期比 ±90 天来判「是不是
同一件事」，就是发现率的分母。样本日期错了 10 个月，判出来的不是「我们漏了」，而是「我们判错了」——那会把
**工具的输入问题**印成一条覆盖结论。

本工具逐条把样本日期拿去问一手来源（openFDA 器械召回 `device/recall`、器械 PMA `device/pma`），写出每条
的判定与**证据记录号**（`res_event_number` / `pma_number`），结果落在一个可复核的产物里：

    docs/radar/RECALL_BASELINE_V0_VERIFICATION.json

**判定只讲日期这件事，不讲「是不是同一件事」。** 五类：

    confirmed     一手来源里有一条记录，日期与样本 date 相差 ≤ same_event_days
    drifted       来源里有记录，但最近的一条离样本 date 超过 same_event_days（差多少天写出来）
    not_found     这条声明的查询在来源里 **0 条**
    unverifiable  样本行没有声明一手来源（例如并购类事件不在 openFDA 里）——不是失败，是「这个来源答不了」
    error         取数失败（网络/HTTP），是**没量到**，不是「没有」

判定旁边**总要带出见证记录**：记录号、命中的日期字段、以及那段器械描述的前 160 字。因为「日期对上了」不等于
「产品对上了」——2026-12-21 实测：`masimo-rad97-2024` 那条，Masimo 在 2024-04-12 的召回是 **Rad-G**，样本行写
的是 Rad-97 / Radical / pulse oximeter。日期相差 19 天，`product_words_matched` 里只有那个通用词
`pulse oximeter` 命中，描述里写的是 Rad-G。工具不替人下结论，它把见证那段字印在判定旁边，读的人一眼能看见。
以前这种事只有把记录翻出来才发现，而**没人会去翻一条印着「confirmed」的行**。

**404 不是「没有」。** openFDA 用 404 表示 no matches；但字段名写错（比如 `event_date` 而不是
`event_date_posted`）**也是** 404，看起来一模一样（`docs/DATA_STRATEGY.md` §2d 记过这个坑）。所以：查询串**原样**
写进产物，404 判 `not_found` 并同时把查询串印出来——「这个查询没有命中」与「这类事件在来源里没有」是两句话。
字段名写错的 `not_found` 是可修的，看见查询串就能修。

**输出跟着样本走。** 产物里记下被核验样本的 sha256。样本一改，产物就是关于**旧样本**的陈述；`tests/
test_recall_baseline_verify_primary_source.py` 用这一条把关：改了样本就得重跑本工具（需要网络），否则测试会
直接说出「验证产物是对旧样本的」。

只读，不改台账、不改样本。用法：

    python tools/ops/recall_baseline_verify.py                      # 默认样本与默认产物路径
    python tools/ops/recall_baseline_verify.py --json               # 打到 stdout，不写文件
    python tools/ops/recall_baseline_verify.py --out /tmp/v.json    # 写到别处
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
#: The sample and its verification artifact are **tracked**, so both defaults resolve next to the code rather than
#: into one machine's deploy layout (the mistake `recall_baseline.py` shipped and fixed on 2026-12-20).
DEFAULT_SAMPLE = str(_REPO_ROOT / "docs" / "radar" / "RECALL_BASELINE_V0.json")
DEFAULT_OUT = str(_REPO_ROOT / "docs" / "radar" / "RECALL_BASELINE_V0_VERIFICATION.json")

#: The tolerance the instrument itself uses to call a hit **this** event. A row that fails it here would also fail
#: it in `recall_baseline.py`, so the two numbers must not drift apart (`recall_baseline.SAME_EVENT_DAYS`).
SAME_EVENT_DAYS = 90

#: What each declared source means: the openFDA endpoint, the date fields that can carry the event's own date, the
#: record id worth quoting as evidence, and the text a reader can check the **product** against.
SOURCES: dict[str, dict] = {
    "openfda_device_recall": {
        "endpoint": "recall",
        "date_fields": ("event_date_posted", "event_date_initiated"),
        "id_field": "res_event_number",
        "text_fields": ("product_description",),
        "firm_field": "recalling_firm",
    },
    "openfda_device_pma": {
        "endpoint": "pma",
        "date_fields": ("decision_date",),
        "id_field": "pma_number",
        "text_fields": ("trade_name", "generic_name"),
        "firm_field": "applicant",
    },
}

#: How many records to ask for per event. The verdict is 「最近的一条记录离样本日期多远」, so a truncation could in
#: principle hide a nearer record; the count actually returned is written beside the verdict (`records`) so a
#: truncated read is visible rather than assumed away.
DEFAULT_LIMIT = 100
#: Seconds for one HTTP request. A slow source must not turn a verification run into a hang.
DEFAULT_TIMEOUT = 30.0
#: Characters of the witness description kept in the artifact: enough to read the device name, short enough that
#: ten events stay a file a person can open.
WITNESS_TEXT_CHARS = 160


def _as_date(text) -> date | None:
    """A date-only or ISO timestamp string as a **UTC date**, or None. Never raises: the sample is hand-edited."""
    if not text or not isinstance(text, str):
        return None
    cleaned = text.strip().replace("Z", "+00:00")
    try:
        if len(cleaned) <= 10:
            return date.fromisoformat(cleaned)
        moment = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc)
    return moment.date()


def _candidates(records: list[dict], spec: dict) -> list[dict]:
    """Every dated record as `{date, field, record_id, text}`, one entry per usable date field.

    A record can carry both `event_date_posted` and `event_date_initiated` (they can be months apart: the
    `docs/DATA_STRATEGY.md` §2d example has posted 2024-12-02 and initiated 2024-09-26), so both are candidates and
    the witness says which one matched. A record with no usable date in any field is skipped — not counted as a
    zero-day agreement.
    """
    out: list[dict] = []
    for record in records:
        record_id = record.get(spec["id_field"])
        text = " · ".join(str(record.get(field) or "") for field in spec["text_fields"]).strip(" ·")
        firm = str(record.get(spec["firm_field"]) or "")
        for field in spec["date_fields"]:
            when = _as_date(record.get(field))
            if when is None:
                continue
            out.append({"date": when.isoformat(), "field": field, "record_id": record_id,
                        "text": text, "firm": firm})
    return out


def _nearest(candidates: list[dict], sample_date: date) -> dict | None:
    """The candidate whose date is closest to `sample_date`, ties broken by field order then record id.

    Deterministic on purpose: a verification artifact that changes between two identical runs cannot be diffed,
    and this file is committed.
    """
    if not candidates:
        return None
    return min(candidates,
               key=lambda item: (abs((date.fromisoformat(item["date"]) - sample_date).days),
                                 item["field"], str(item["record_id"])))


def _product_words_matched(text: str, product_any) -> list[str]:
    """Which of the sample row's product words appear in the witness text.

    Reported because a matching date is not a matching device: on 2026-12-21 `masimo-rad97-2024` matched a
    2024-04-12 Masimo recall whose product is **Rad-G** — only the generic word `pulse oximeter` was in the text,
    `Rad-97` and `Radical` were not. The verdict is about the date; this list is what tells the reader whether the
    witness is the same device.
    """
    if not isinstance(product_any, (list, tuple)):
        return []
    lowered = (text or "").lower()
    return [word for word in product_any if isinstance(word, str) and word.strip()
            and word.lower() in lowered]


def openfda(endpoint: str, query: str, *, limit: int = DEFAULT_LIMIT,
            timeout: float = DEFAULT_TIMEOUT) -> tuple[list[dict], str | None]:
    """Run one openFDA search. Returns `(records, error)`; never raises.

    openFDA answers **404 for "no matches"** — and also for a misspelled field name, which looks identical
    (`docs/DATA_STRATEGY.md` §2d: `event_date` instead of `event_date_posted` gives `404 No matches found`, read as
    「没有召回」). So a 404 becomes an empty list here and the caller reports `not_found` **with the query string
    printed**, which is the only way to tell the two apart. Every other failure is an `error` — 「没量到」, never
    「没有」.
    """
    url = (f"https://api.fda.gov/device/{endpoint}.json"
           f"?search={urllib.parse.quote(query)}&limit={int(limit)}")
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return [], None
        return [], f"HTTP {exc.code} {exc.reason}"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        return [], f"{type(exc).__name__}: {exc}"
    results = payload.get("results")
    return (results if isinstance(results, list) else []), None


def verify_event(event: dict, fetch=openfda, *, same_event_days: int = SAME_EVENT_DAYS,
                 limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """One sample row against its declared primary source. Six verdicts, each one a different sentence.

    `unverifiable` is not a failure: a 并购 event is not in openFDA at all, and saying so is more useful than
    quietly counting it as checked. `error` is not `not_found`: the tool must never report 「来源里没有」 when what
    happened was 「这次没取到」.
    """
    row = {"id": event.get("id"), "kind": event.get("kind"), "sample_date": event.get("date")}
    spec_declared = event.get("verify")
    if not isinstance(spec_declared, dict) or not spec_declared.get("source"):
        row.update({"verdict": "unverifiable", "reason": "样本行没有声明一手来源（verify）",
                    "query": None, "records": 0, "witness": None, "drift_days": None,
                    "product_words_matched": []})
        return row
    source = str(spec_declared.get("source"))
    query = str(spec_declared.get("query") or "")
    row.update({"source": source, "query": query})
    spec = SOURCES.get(source)
    if spec is None:
        row.update({"verdict": "unverifiable",
                    "reason": f"未知来源 {source}（只认 {', '.join(sorted(SOURCES))}）",
                    "records": 0, "witness": None, "drift_days": None, "product_words_matched": []})
        return row
    sample_date = _as_date(event.get("date"))
    if sample_date is None:
        # A row whose own date is not a date cannot be compared with anything: that is a finding about the
        # **sample**, not about the source, and it is reported as such instead of as a 0-day agreement.
        row.update({"verdict": "unverifiable", "reason": "样本行的 date 不是日期，无从比对",
                    "records": 0, "witness": None, "drift_days": None, "product_words_matched": []})
        return row
    if not query:
        row.update({"verdict": "unverifiable", "reason": "verify 里没有 query",
                    "records": 0, "witness": None, "drift_days": None, "product_words_matched": []})
        return row

    records, error = fetch(spec["endpoint"], query, limit=limit, timeout=timeout)
    if error:
        row.update({"verdict": "error", "reason": error, "records": 0, "witness": None,
                    "drift_days": None, "product_words_matched": []})
        return row
    row["records"] = len(records)
    if not records:
        row.update({"verdict": "not_found", "reason": "查询在来源里 0 条命中（可能是字段名写错，见 query）",
                    "witness": None, "drift_days": None, "product_words_matched": []})
        return row

    candidates = _candidates(records, spec)
    witness = _nearest(candidates, sample_date)
    if witness is None:
        row.update({"verdict": "not_found",
                    "reason": f"{len(records)} 条记录都没有可用的日期字段，判不了日期",
                    "witness": None, "drift_days": None, "product_words_matched": []})
        return row
    drift = (date.fromisoformat(witness["date"]) - sample_date).days
    within = abs(drift) <= same_event_days
    row.update({
        "verdict": "confirmed" if within else "drifted",
        "reason": (f"最近的一手记录离样本日期 {drift:+d} 天（容差 ±{same_event_days} 天）"),
        "drift_days": drift,
        "witness": {"record_id": witness["record_id"], "date": witness["date"], "field": witness["field"],
                    "firm": witness["firm"][:WITNESS_TEXT_CHARS],
                    "text": witness["text"][:WITNESS_TEXT_CHARS]},
        "product_words_matched": _product_words_matched(witness["text"], event.get("product_any")),
    })
    return row


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(sample_path: str = DEFAULT_SAMPLE, *, fetch=openfda, same_event_days: int = SAME_EVENT_DAYS,
        limit: int = DEFAULT_LIMIT, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """Verify every row of the sample and return the artifact as a dict (also written by `main`)."""
    sample = json.loads(Path(sample_path).read_text(encoding="utf-8"))
    events = sample.get("events") or []
    rows = [verify_event(event, fetch, same_event_days=same_event_days, limit=limit, timeout=timeout)
            for event in events]
    tally = {name: sum(1 for row in rows if row["verdict"] == name)
             for name in ("confirmed", "drifted", "not_found", "unverifiable", "error")}
    return {
        "schema": "medradar.recall_baseline_verification.v0",
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sample": {"path": _display_path(sample_path), "sha256": _sha256(sample_path),
                   "compiled_at": sample.get("compiled_at"), "events": len(events)},
        "same_event_days": same_event_days,
        "what": ("每条样本行声明的 openFDA 查询，其最近的一条记录离样本日期多少天。只判日期，"
                 "不判「是不是同一件事」；见证记录的器械描述写在 witness.text 里，"
                 "product_words_matched 说明样本的产品词有没有出现在那段字里。"),
        "summary": {"events": len(rows), **tally},
        "events": rows,
    }


def _display_path(path: str) -> str:
    """A repo-relative path when the file is in the repo, so the committed artifact does not carry one machine's
    absolute layout (the same reason `recall_baseline.py` stopped defaulting to `/srv/medradar/...`)."""
    try:
        return str(Path(path).resolve().relative_to(_REPO_ROOT))
    except ValueError:
        return str(path)


def _line(row: dict) -> str:
    mark = {"confirmed": "✓", "drifted": "~", "not_found": "✗", "unverifiable": "·", "error": "!"}[row["verdict"]]
    head = f"  {mark} {str(row.get('id')):<28} {str(row.get('sample_date') or '—'):<12}"
    if row["verdict"] in ("unverifiable", "error"):
        return head + (row.get("reason") or "")
    if row["verdict"] == "not_found":
        return head + f"来源 0 条 · {row.get('query')}"
    witness = row["witness"]
    matched = row.get("product_words_matched") or []
    return (head + f"↔ {witness['date']}（{witness['field']} {witness['record_id']}）"
            f" 差 {row['drift_days']:+d} 天 · 产品词命中 {matched if matched else '**无**'}"
            f" · {witness['text'][:60]}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sample", default=DEFAULT_SAMPLE)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--json", action="store_true", help="打到 stdout，不写产物文件")
    args = parser.parse_args(argv)

    if not Path(args.sample).is_file():
        print(f"样本文件不存在：{args.sample}\n  用 --sample 指定，或确认仓库里的 "
              f"docs/radar/RECALL_BASELINE_V0.json 在位", file=sys.stderr)
        return 2

    report = run(args.sample, limit=args.limit, timeout=args.timeout)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1 if report["summary"]["error"] else 0

    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = report["summary"]
    print(f"漏报基准 v0 一手来源核验 · {summary['events']} 条 · 容差 ±{report['same_event_days']} 天 · "
          f"{report['checked_at']}")
    print(f"样本 {report['sample']['path']} sha256 {report['sample']['sha256'][:12]}… "
          f"（compiled_at {report['sample']['compiled_at']}）")
    print(f"日期一致 {summary['confirmed']} · 日期漂移 {summary['drifted']} · 来源 0 条 {summary['not_found']} · "
          f"无法核验 {summary['unverifiable']} · 取数失败 {summary['error']}")
    for row in report["events"]:
        print(_line(row))
    print(f"产物 {_display_path(args.out)}（跟着样本走：改样本就要重跑，sha256 对不上测试会说出来）")
    if summary["error"]:
        print("取数失败的行**不算**「来源里没有」：那是这次没量到，重跑", file=sys.stderr)
    return 1 if summary["error"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
