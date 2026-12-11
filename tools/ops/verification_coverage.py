#!/usr/bin/env python3
"""核对覆盖率：每一条事件是不是**确实被看过**，以及「看过」这件事还能不能查。

**为什么不能只数「48 小时内被核对过的比例」。** 2026-12-11 实测 1,246/1,999 = 62.3%，看上去像三分之一没在看。
但那 37.7% 里有 `sec_edgar` 的 192 条：它的扫描窗口是 3 天，**五天前的公告永远不会再进窗口**——
按尾部数比例，等于用一个滚动窗口去评价一条永远够不到的长尾。所以本工具先看**头部**：
每个源**最新一条**事件是什么时候被核对的。头部陈旧才是真问题，尾部陈旧是窗口的正常结果。

**第四件事：证据必须是能证明「看过」的那种（R48）。** R47 的判据是「扫描行最近跑了、ound=0」。实测
2026-12-11：
ews、
ss_media 这两步的 ound 字段**永远是 0**，真正的产出写在备注里的 
ew=/upd=——
用 ound==0 当证据，会把整片新闻源的陈旧判成「上游安静」，制造一次虚假的全绿。而且被节奏闸门跳过的行
（备注 skipped by cadence）也不是「看过」。于是收紧为四条同时成立：ok · 6 小时内 · stored==0 且
updated==0 · 备注不是跳过。少一条就只算「没证据」，判回 STALE-HEAD。

**第五件事：宽限倍数是我拍的，现在改成实测节奏（R53）。** R47 给「头部陈旧」留了一道宽限：`声明节奏 × 2.5`。
实测 2026-12-11 各源的**实际发布间隔中位/p90**（`intel_event` 里不同发布日的间隔）：

    health_canada  85 天（3 个日期）      <- 头部 59 小时对它完全正常
    sec_edgar       2 天（p90 6 天）
    uspto_patents   7 天（p90 14 天）
    news_odt        少数样本              <- 只能回落到声明节奏

`health_canada` 声明 24 小时，于是 `×2.5 = 60 小时`，而它头部 59 小时——**判定在 58.9h/59h 之间来回翻转**，
两次都是我的系数在说话，不是数据。现在阈值 = 该源自己的 **p90 间隔**（样本 ≥4 时），样本不足才回落到声明节奏。
读者能看到尺子：每行带 `interval_samples` 与 `expected_hours`。

**第六件事：样本不足时，用上游的命中率估节奏（R54）。** R53 之后仍有一类源落到 `global-floor`：`news_mdo` 只有
2 条事件，算不出发布间隔，于是拿 12 小时的地板去判一个**交易线索**车道——而它的节奏本质上是「多少条稿子会被写成
事件」。这个数只能问上游：把 feed 的条目按同一条车道过滤一遍，`命中间隔 = feed 覆盖天数 / 命中条数`。
   实测 2026-12-11 `news_mdo`：25 条、命中 2 条、覆盖 6 天 → 约 3 天一条。
   这个估计标 `feed-hit-rate`，并带上 `matched/items/span_days`，因为它比实测节奏弱、比全局地板强。
默认不联网（`--with-feeds` 才发请求）：一个读台账的指标不该在你没同意时访问外部站点。

**第三件事：安静不等于没在看（R47）。** R46 把 `sec_edgar` 判成 STALE-HEAD（头部 59 小时）。查下去发现扫描
每两小时都在跑、每次 `found=0`，而把窗口放宽到 30 天，最新一条 8-K 就是 12-03——**那 8 家公司在观察名单上确实
八天没报备**。所以「头部陈旧」有两种：源自己没新东西（`QUIET-UPSTREAM`）、和我们真的没在看（`STALE-HEAD`）。
区分它们的证据只有一件：该源**最近的扫描行**是否在跑且报 0。R36 已经为供给建立过同一条区分，这里把它用在第二个
指标上——否则「安静」每隔几天就会被报成一次事故。

**第二个发现（R46 修的）**：三天内写入的 442 条事件 `last_verified_at IS NULL`——
**最新的记录反而是「从未被核对」**，因为适配器没填这个字段而 INSERT 原样写 NULL。
一个列的语义反了，比例就永远算对不了。

**一项永远为绿的检查不是检查（R55）。** 修完 R53/R54 之后，这张表里每一行都是 `OK` 或 `RETIRED`——于是没有证据
说明它还**能**变红。`--prove-red` 在**临时副本**上把某个源的核对时刻人为推旧，再跑一次同一个 `coverage()`：

    结论不是「我读了代码觉得它会红」，而是「拿这份台账的真实形状，它确实红了」。

`--prove-verdicts` 把**每条判定分支**都在真实形状上跑一遍：`STALE-HEAD`（推旧头部）、`QUIET-UPSTREAM`
（推旧头部 + 一条真实形状的「跑了且报 0」扫描行）、`feed-hit-rate`（样本不足 + 上游命中率）、`RETIRED`
（退役源在任何阈值下都不该变红）。参考 `--prove-red` 只证了第一条，四条全绿这项指标才算可信。

不碰生产库（复制到临时目录），失败时以非零码退出——**一个不能被证明会失败的指标，应该被降级成参考，不该留在判定位上。**

只读。用法：

    python tools/ops/verification_coverage.py
    python tools/ops/verification_coverage.py --json
    python tools/ops/verification_coverage.py --stale-hours 6
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone

from medradar.intelligence.events.steps import step_for
from pathlib import Path

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"

#: 头部超过这么多小时没被核对，就算「看着的是一条停在过去的流」。2 小时是事件链的节拍，12 小时留出夜间空档。
STALE_HEAD_HOURS = 12.0


def _moment(value: object) -> datetime | None:
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


DEFAULT_EVENTS_SCAN = "/srv/medradar/data/radar/events_scan.jsonl"

#: 一条「静默」的扫描行必须在这么多小时内出现过，才算证明「我们在看」。
QUIET_PROOF_HOURS = 6.0


def _scan_evidence(path: str | Path, now: datetime) -> dict[str, dict]:
    """Each source's most recent scan row: when it ran, and whether it found anything.

    This is the only evidence that separates "the upstream published nothing" from "nobody is looking".
    """
    target = Path(str(path))
    if not target.is_file():
        return {}
    out: dict[str, dict] = {}
    for line in target.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        source = str(row.get("source") or "")
        stamp = _moment(row.get("at"))
        if not source or stamp is None:
            continue
        previous = out.get(source)
        if previous is None or stamp > previous["at"]:
            out[source] = {"at": stamp, "found": int(row.get("found") or 0),
                           "stored": int(row.get("stored") or 0), "updated": int(row.get("updated") or 0),
                           "ok": bool(row.get("ok")), "note": str(row.get("note") or "")[:60]}
    for source, row in out.items():
        row["age_hours"] = round((now - row["at"]).total_seconds() / 3600, 1)
    return out


def publication_intervals(db: str) -> dict[str, tuple[float, int]]:
    """Each source's **own** publication rhythm: (p90 gap in days, number of distinct days).

    Measured from the ledger rather than declared in config, because the declaration is how often *we* scan. A source
    that publishes every 85 days cannot be called stale at 59 hours - which is exactly the flip-flop R47's
    hand-picked `x2.5` grace produced for `health_canada`.
    """
    from datetime import date as _date

    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    try:
        days: dict[str, set[str]] = {}
        for row in connection.execute(
                "SELECT source_id, substr(COALESCE(source_published_at, event_date), 1, 10) AS d"
                " FROM intel_event WHERE d IS NOT NULL AND d != '' GROUP BY 1, 2"):
            days.setdefault(str(row[0]), set()).add(str(row[1]))
    finally:
        connection.close()
    out: dict[str, tuple[float, int]] = {}
    for source, values in days.items():
        try:
            stamps = sorted(_date.fromisoformat(day) for day in values if len(day) == 10)
        except ValueError:
            continue
        if len(stamps) < 2:
            continue
        gaps = sorted((b - a).days for a, b in zip(stamps, stamps[1:]))
        p90 = gaps[max(0, min(len(gaps) - 1, int(len(gaps) * 0.9) - 1))]
        out[source] = (float(p90), len(stamps))
    return out


def feed_hit_rates(db: str, *, feeds: dict[str, str] | None = None) -> dict[str, dict]:
    """Estimate a source's production rhythm from **the upstream feed's own hit rate**.

    For a lane that stores only some of what a feed publishes (deal leads), the event interval is not the feed's
    publishing interval - it is "how often does something match". That is measurable only at the source.
    """
    from medradar.intelligence.events.news_rss import fetch_feed, lead_events

    # 从包里取，不从另一个工具里取：直接运行脚本时 sys.path 是脚本目录，`tools.*` 多半 import 不到，
    # 而 except 会把失败变成一个空字典——R54 就是这样让 `news_mdo` 退回 12 小时地板的。
    from medradar.intelligence.events.feeds import LANE_OF_SOURCE, all_feeds
    feeds = dict(feeds if feeds is not None else all_feeds())
    out: dict[str, dict] = {}
    for source, url in feeds.items():
        try:
            items = fetch_feed(source, url)
        except Exception:  # noqa: BLE001 - unreachable feed simply yields no estimate
            continue
        if not items:
            continue
        stamps = [str(item.get("published") or "") for item in items]
        days = sorted({stamp[:10] for stamp in stamps if len(stamp) >= 10})
        span = 0
        if len(days) >= 2:
            try:
                from datetime import date

                span = (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days
            except ValueError:
                span = 0
        if LANE_OF_SOURCE.get(source, "leads") == "media":
            matched = len(items)
        else:
            matched = len(lead_events(items))
        out[source] = {"items": len(items), "matched": matched, "span_days": span,
                       "gap_days": round(span / matched, 1) if matched and span else None}
    return out


def coverage(db: str, *, stale_hours: float = STALE_HEAD_HOURS,
             events_scan: str | Path | None = None,
             hit_rates: dict[str, dict] | None = None) -> dict:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        now = datetime.now(timezone.utc)
        scans = _scan_evidence(events_scan or DEFAULT_EVENTS_SCAN, now)
        intervals = publication_intervals(db)
        try:
            cadences = {str(row[0]): row[1] for row in
                        connection.execute("select source_id, cadence_hours from source_state")}
        except sqlite3.Error:
            cadences = {}
        rows = []
        for row in connection.execute("""
                SELECT source_id,
                       COUNT(*) AS events,
                       SUM(CASE WHEN last_verified_at IS NULL THEN 1 ELSE 0 END) AS never_verified,
                       SUM(CASE WHEN last_verified_at > datetime('now','-2 days') THEN 1 ELSE 0 END) AS verified_48h,
                       MAX(last_verified_at) AS newest_verified,
                       MAX(COALESCE(source_published_at, event_date)) AS newest_event
                  FROM intel_event GROUP BY 1 ORDER BY events DESC"""):
            head = _moment(row["newest_verified"])
            age = round((now - head).total_seconds() / 3600, 1) if head else None
            # **每个源用自己的节拍判，不用一个全局数**。实测 2026-12-11：nih_reporter / uspto_patents 的头部
            # 是 14.7 小时，看着像停了，其实它们本来就是日更——用 12 小时一刀切会把「按自己的节奏正常」
            # 判成陈旧，这正是 R35 早已修过的错误类别（一个全局阈值去量不同节拍的源）。
            rhythm, samples = intervals.get(str(row["source_id"]), (0.0, 0))
            cadence = cadences.get(str(row["source_id"]))
            # 两个间隔（3 个日期）就能给出一把比「声明 × 2.5」好得多的尺子——`health_canada` 实测只有 3 个
            # 发布日、间隔 85 天，而声明是 24 小时。样本 3-4 个时标 `measured-thin`：尺子来自实测，但样本薄，
            # 读者该知道这一点。**宁可标薄，也不用一个我拍的系数替代测量。**
            if samples >= 3 and rhythm:
                limit = max(stale_hours, rhythm * 24.0)
                ruler = "measured-p90" if samples >= 4 else "measured-thin"
            elif cadence:
                # 样本不足时回落到声明节奏，**并说明是回落**：`x2.5` 是抖动余量，不是测量。
                limit = max(stale_hours, float(cadence) * 2.5)
                ruler = "declared-x2.5"
            else:
                hit = (hit_rates or {}).get(str(row["source_id"])) or {}
                if hit.get("gap_days"):
                    # 比全局地板强、比实测节奏弱：来源是「上游有多少条会变成事件」。
                    limit = max(stale_hours, float(hit["gap_days"]) * 24.0)
                    ruler = "feed-hit-rate"
                else:
                    limit = stale_hours
                    ruler = "global-floor"
            from medradar.intelligence.events.retired import is_retired

            if is_retired(str(row["source_id"])):
                # 退役源没有生产者，头部自然会旧；把它报成「没人看」等于把决定当成事故。
                verdict = "RETIRED"
            elif row["never_verified"] == row["events"]:
                verdict = "NEVER-VERIFIED"
            elif age is None:
                verdict = "NO-STAMP"
            elif age > limit:
                # 头部陈旧，但**最近一次扫描跑了、而且真的什么都没产出** → 上游安静，不是我们没在看。
                # 用**步骤标签**而不是源 id：news_medcity 骑在 news 这一步上，那也是唯一存在的行。
                # R44 为节奏审计学过同一条事实，现在它只有一份定义
                # （medradar/intelligence/events/steps.py），第二个工具不可能再学错一次。
                proof = scans.get(step_for(str(row["source_id"])))
                watched = (proof is not None and proof["ok"]
                           and proof["age_hours"] <= QUIET_PROOF_HOURS
                           # 三个计数**都为 0** 才算「跑了且没有产出」。
                           # `found` 对有些步骤是死字段（永远 0），所以它不能单独构成证据，
                           # 但也不能被忽略：一个报 found=3 却 stored=0 的扫描是「看见了却没留下」，
                           # 那正是问题在我们这一侧的情形。
                           and proof["found"] == 0
                           and proof["stored"] == 0 and proof["updated"] == 0
                           and not proof["note"].startswith("skipped by cadence"))
                verdict = "QUIET-UPSTREAM" if watched else "STALE-HEAD"
            else:
                verdict = "OK"
            rows.append({
                "source": str(row["source_id"]),
                "events": int(row["events"]),
                "verified_48h": int(row["verified_48h"] or 0),
                "never_verified": int(row["never_verified"] or 0),
                "newest_verified": row["newest_verified"],
                "newest_event": row["newest_event"],
                "head_age_hours": age,
                "stale_after_hours": round(limit, 1),
                "ruler": ruler,
                "interval_samples": samples,
                "hit_rate": (hit_rates or {}).get(str(row["source_id"])),
                "scan_age_hours": (scans.get(str(row["source_id"])) or {}).get("age_hours"),
                "verdict": verdict,
            })
    finally:
        connection.close()
    total = sum(row["events"] for row in rows)
    verified = sum(row["verified_48h"] for row in rows)
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stale_hours": float(stale_hours),
        "events": total,
        "verified_48h": verified,
        "share_48h": round(verified / total, 4) if total else None,
        "never_verified": sum(row["never_verified"] for row in rows),
        "stale_head": [row["source"] for row in rows if row["verdict"] == "STALE-HEAD"],
        "quiet_upstream": [row["source"] for row in rows if row["verdict"] == "QUIET-UPSTREAM"],
        "retired": [row["source"] for row in rows if row["verdict"] == "RETIRED"],
        "never_verified_sources": [row["source"] for row in rows if row["verdict"] == "NEVER-VERIFIED"],
        "rows": rows,
    }


def prove_red(db: str, *, days: int = 40) -> dict:
    """Age one source's verification stamp on a **copy** and confirm the tool reports STALE-HEAD.

    Returns {source, before, after, flipped}. A tool that cannot be made to fail is not measuring anything.
    """
    import shutil
    import tempfile

    workdir = Path(tempfile.mkdtemp(prefix="coverage-prove-"))
    copy = workdir / "radar.db"
    shutil.copy2(db, copy)
    try:
        baseline = coverage(str(copy), events_scan=None)
        candidates = [row for row in baseline["rows"] if row["verdict"] == "OK" and row["events"] > 0]
        if not candidates:
            return {"source": None, "before": None, "after": None, "flipped": False,
                    "reason": "no OK row to age"}
        # 选事件最多的那一行：它最可能被判 OK，也最能说明问题。
        target = max(candidates, key=lambda row: row["events"])
        connection = sqlite3.connect(copy)
        connection.execute(
            "UPDATE intel_event SET last_verified_at = datetime('now', ?) WHERE source_id = ?",
            (f"-{int(days)} days", target["source"]))
        connection.commit()
        connection.close()
        after = coverage(str(copy), events_scan=None)
        aged = next((row for row in after["rows"] if row["source"] == target["source"]), None)
        return {"source": target["source"], "before": target["verdict"],
                "after": (aged or {}).get("verdict"),
                "aged_head_hours": (aged or {}).get("head_age_hours"),
                "threshold_hours": (aged or {}).get("stale_after_hours"),
                "flipped": bool(aged and aged["verdict"] == "STALE-HEAD")}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def prove_verdicts(db: str, events_scan: str | Path | None = None) -> list[dict]:
    """Every verdict branch, proved on a **copy** of the real ledger and the real scan log.

    Each case states what it expects and returns what it got; a branch that never fires is a branch nobody can
    trust, and the difference between "all OK" and "cannot fail" is exactly what this measures.
    """
    import json as _json
    import shutil
    import tempfile

    # **一次只留一份副本。** 生产库 1.2 GB，四个分支若同时留副本就是 4.8 GB——`/tmp` 只有 5.5 GB 可用，
    # 这不是理论风险（实测 2026-12-11：db 1.2G、/tmp 余 5.5G）。每个 case 用完即删。
    workdir = Path(tempfile.mkdtemp(prefix="coverage-verdicts-"))
    results: list[dict] = []

    def _copy(name: str) -> Path:
        target = workdir / name
        shutil.copy2(db, target)
        return target

    try:
        baseline = coverage(db, events_scan=None)
        rows = {row["source"]: row for row in baseline["rows"]}
        busy = max((row for row in baseline["rows"] if row["verdict"] == "OK"),
                   key=lambda row: row["events"], default=None)
        retired = next((row for row in baseline["rows"] if row["verdict"] == "RETIRED"), None)
        thin = next((row for row in baseline["rows"]
                     if row["verdict"] in ("OK", "STALE-HEAD") and row["interval_samples"] < 3), None)

        def _case(branch: str, expected: str, got: str | None, note: str = "") -> None:
            results.append({"branch": branch, "expected": expected, "got": got,
                            "ok": got == expected, "note": note})

        # 1) STALE-HEAD: 把最忙的源推旧
        if busy:
            copy = _copy("stale.db")
            connection = sqlite3.connect(copy)
            connection.execute("UPDATE intel_event SET last_verified_at = datetime('now','-40 days')"
                               " WHERE source_id = ?", (busy["source"],))
            connection.commit()
            connection.close()
            got = next((row["verdict"] for row in coverage(str(copy), events_scan=None)["rows"]
                        if row["source"] == busy["source"]), None)
            _case("STALE-HEAD", "STALE-HEAD", got, f"{busy['source']} aged 40d")
            copy.unlink(missing_ok=True)
        else:
            _case("STALE-HEAD", "STALE-HEAD", None, "no OK row to age")

        # 2) QUIET-UPSTREAM: 同一个推旧，但给一条真实形状的「跑了且报 0」
        if busy:
            copy2 = _copy("quiet.db")
            connection = sqlite3.connect(copy2)
            connection.execute("UPDATE intel_event SET last_verified_at = datetime('now','-40 days')"
                               " WHERE source_id = ?", (busy["source"],))
            connection.commit()
            connection.close()
            step = None
            try:
                from medradar.intelligence.events.steps import step_for
                step = step_for(busy["source"])
            except Exception:  # noqa: BLE001
                step = busy["source"]
            scan = workdir / "events_scan.jsonl"
            with scan.open("w", encoding="utf-8") as handle:
                handle.write(_json.dumps({
                    "at": datetime.now(timezone.utc).isoformat(), "source": step, "ok": True,
                    "found": 0, "stored": 0, "updated": 0, "note": "found=0 new=0 upd=0"},
                    ensure_ascii=False) + "\n")
            got = next((row["verdict"] for row in
                        coverage(str(copy2), events_scan=str(scan))["rows"]
                        if row["source"] == busy["source"]), None)
            _case("QUIET-UPSTREAM", "QUIET-UPSTREAM", got, f"{busy['source']} aged + a zero-output scan row")
            copy2.unlink(missing_ok=True)

        # 3) feed-hit-rate: 分支的条件是**没有实测节奏、也没有声明节奏**，但有上游命中率。
        #    实测 2026-12-11 第一次跑：选了 `news_mpo`（10 条事件、<3 个发布日），而它有声明节奏 3h，
        #    于是判定落在 `declared-x2.5` 先一步的分支上——不是分支坏了，是**我构造的条件不对**。
        #    正确做法是在副本上把该源的声明节奏去掉，构造出分支真正的前提。
        if thin:
            copy4 = _copy("hitrate.db")
            connection = sqlite3.connect(copy4)
            try:
                connection.execute("DELETE FROM source_state WHERE source_id = ?", (thin["source"],))
            except sqlite3.Error:
                pass
            connection.commit()
            connection.close()
            hit = {thin["source"]: {"items": 25, "matched": 2, "span_days": 16, "gap_days": 8.0}}
            aged = coverage(str(copy4), events_scan=None, hit_rates=hit)
            got_row = next((row for row in aged["rows"] if row["source"] == thin["source"]), None)
            _case("feed-hit-rate", "feed-hit-rate", (got_row or {}).get("ruler"),
                  f"{thin['source']} with its cadence removed and an upstream hit rate")
            copy4.unlink(missing_ok=True)
        else:
            _case("feed-hit-rate", "feed-hit-rate", None, "no thin source available")

        # 4) RETIRED: 退役源在任何阈值下都不该变红
        if retired:
            copy3 = _copy("retired.db")
            connection = sqlite3.connect(copy3)
            connection.execute("UPDATE intel_event SET last_verified_at = datetime('now','-400 days')"
                               " WHERE source_id = ?", (retired["source"],))
            connection.commit()
            connection.close()
            got = next((row["verdict"] for row in coverage(str(copy3), events_scan=None)["rows"]
                        if row["source"] == retired["source"]), None)
            _case("RETIRED", "RETIRED", got, f"{retired['source']} aged 400d")
            copy3.unlink(missing_ok=True)
        else:
            _case("RETIRED", "RETIRED", None, "no retired source in the ledger")
        return results
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--stale-hours", type=float, default=STALE_HEAD_HOURS)
    parser.add_argument("--events-scan", default=DEFAULT_EVENTS_SCAN,
                        help="事件链日志；用它证明「安静」是上游没东西，还是我们没在看")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--write", default=None,
                        help="把反向检验结果写到这个路径，供 radar_health 读取（不要让它每次自己跑一遍 1.2GB 副本）")
    parser.add_argument("--prove-verdicts", action="store_true",
                        help="逐条证明每个判定分支都会触发（副本上跑，不碰生产库）")
    parser.add_argument("--prove-red", action="store_true",
                        help="在临时副本上把一个源的头做旧，证明这项检查真的会变红")
    parser.add_argument("--with-feeds", action="store_true",
                        help="样本不足的源改用上游命中率估节奏（会联网抓 feed，默认不联网）")
    args = parser.parse_args(argv)

    if args.prove_verdicts:
        results = prove_verdicts(args.db, args.events_scan)
        if args.json:
            print(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            print("逐分支反向检验 · 每条都在副本上跑真实形状")
            for item in results:
                mark = "ok  " if item["ok"] else "MISS"
                print(f"  [{mark}] {item['branch']:<14} 期望 {item['expected']:<15}"
                      f" 实际 {str(item['got']):<15} {item['note']}")
        missing = [item["branch"] for item in results if not item["ok"]]
        if args.write:
            payload = {
                "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "all_fired": not missing,
                "branches": results,
                "missing": missing,
            }
            # Round 758 (R58). **这个文件归运行它的服务用户所有。** 实测 2026-12-11：我第一次手动跑（root）
            # 建出了 root 所有的 `coverage_proof.json`，随后 `User=medradar` 的定时器每次都 PermissionError，
            # 而 `systemctl is-enabled/ list-timers` 全都正常——装了、启了、有 next run，**仍然跑不通**。
            # 所以：写不进去时给一句能直接动手的话，而不是只留一个 traceback。
            try:
                Path(args.write).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
            except OSError as error:
                import os

                owner = "?"
                try:
                    owner = str(Path(args.write).stat().st_uid)
                except OSError:
                    pass
                print(f"  写不进 {args.write}（uid={os.getuid()}，文件属主 uid={owner}）："
                      f"{type(error).__name__}。"
                      f"这个文件应该由运行它的服务用户拥有（chown <服务用户> {args.write}）。")
                return 2
            print(f"  结果已写入 {args.write}")
        if missing:
            print(f"  **未触发**：{missing}——这些判定不能算数。")
            return 1
        print("  四条分支全部触发：结论来自测量，不是信念。")
        return 0
    if args.prove_red:
        result = prove_red(args.db)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif result.get("source"):
            print(f"反向检验 · 把 {result['source']} 的核对时刻推旧："
                  f"{result['before']} -> {result['after']}"
                  f"（头部 {result['aged_head_hours']}h vs 阈值 {result['threshold_hours']}h）")
        else:
            print(f"反向检验失败：{result.get('reason')}")
        if not result.get("flipped"):
            print("  **这项检查没有变红——它现在不是判定，只是参考。**")
            return 1
        print("  检查确实会变红：结论来自一次真实形状的测量，不是读代码得出的信念。")
        return 0
    hit_rates = feed_hit_rates(args.db) if args.with_feeds else {}
    report = coverage(args.db, stale_hours=args.stale_hours, events_scan=args.events_scan,
                      hit_rates=hit_rates)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"核对覆盖率 · {report['checked_at']} · 头部超 {report['stale_hours']:.0f}h 未核对即算陈旧")
    print(f"  {report['events']} 条事件 · 48 小时内核对过 {report['verified_48h']}"
          f"（{100 * (report['share_48h'] or 0):.1f}%）· 从未核对 {report['never_verified']}")
    print(f"  {'source':<24}{'events':>7}{'48h':>7}{'null':>6}{'头部年龄 h':>11}{'阈值 h':>10}{'尺子':>15}  verdict")
    for row in report["rows"]:
        age = "—" if row["head_age_hours"] is None else f"{row['head_age_hours']:.1f}"
        print(f"  {row['source'][:23]:<24}{row['events']:>7}{row['verified_48h']:>7}"
              f"{row['never_verified']:>6}{age:>11}{row.get('stale_after_hours', 0):>10.0f}"
              f"{row.get('ruler', '—'):>15}  {row['verdict']}")
    if report["quiet_upstream"]:
        print(f"  上游安静（扫描在跑、最近一次报 0）：{report['quiet_upstream']}"
              f"——这不是事故，源自己没新东西。")
    if report.get("retired"):
        print(f"  已退役（无生产者，头部旧是自然的）：{report['retired']}")
    if report["stale_head"]:
        print(f"\n  **头部陈旧**：{report['stale_head']}"
              f"\n  尾部陈旧是窗口的正常结果（三天窗口够不到五天前的公告）；头部陈旧才是「这条流停了」。")
    if report["never_verified"]:
        print(f"  从未核对的事件 {report['never_verified']} 条——写入路径没有落核对时刻，"
              f"这会让任何「最近核对过」的比例都偏低（R46 已修写入端）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
