#!/usr/bin/env python3
"""用基准库量发现率：我们到底发现了"应该发现"的多少。

口径（写死，便于复核）
--------------------
* **发现** = 事件库里存在一条事件，其（canonical 收购方, canonical 标的）与基准条目一致，且事件日期相差 ≤ 60 天；
  匹配到多于一条时，取**最早首见**（`first_detected_at` 最小）的那条——发现是第一次知道，
  同一条基准的重复事件行不算第二次发现（2026-12-17 改：以前取 SQLite 扫到的第一条，
  同一个 deal 的 live 3h 与 backfill 1200h 两条事件，报出来的数取决于插入顺序）；
* **延迟** = 事件的 `source_published_at` 到 `first_detected_at` 的小时数，**按相位分开报**：
  `live` 是披露当时就看见（雷达自己的速度，目标函数要的就是这个数），`backfill` 是我们事后回填
  补到多远的窗口——量的是补课距离，不是速度。两者不相加、不混进同一个中位数（2026-12-17 改：
  生产实测 live 37 / backfill 1,919，混算时中位数几乎全是回填的滞后）。库里没有
  `discovery_phase` 列时报一个总数并写明「未分相位」，不假装已经分开。
* **分母按「笔」算，不按「行」算**：基准里同一笔交易写了两种标的（`Vivasure` / `Vivasure Medical Limited`、
  `View Point` / `View Point Medical`）只占一格分母，两条写法的命中事件合起来取最早首见（2026-12-18 改：
  以前一笔交易占两格，且短写法永远匹配不上事件库里的 `Vivasure Medical`，同一笔被报成「发现 1 + 漏报 1」，
  7 条可匹配被算成 7 笔而不是 5 笔）。**归一后完全相同的标的名且同一收购方也算同一笔，不看日期窗口**
  ——同一笔交易在 8-K 与 10-Q 里写着公告日与交割日两个日期（实测 3 对，差 61 / 92 / 169 天），
  46 行因此从 40 笔回到 37 笔。判据与 `build_baseline._clean` 同一份：`baseline_targets.same_deal_rows`；
* **标的必须像个实体名**：`the product rights` / `certain real property adjacent` / `by a third party` / `all`
  是抽取器剪下来的句子碎片，不是对手方，**不进分母**（`baseline_targets.names_a_company`）；
* **漏报原因**分三类：`未监测该企业`（该企业不在任何采集名单里）/ `已监测但未抽出`（企业被采集但事件没进库）/
  `基准条目无标的名`（基准本身不完整，不算我们的漏报）。**基准不完整的条目（缺收购方名或标的名）匹配不上，
  因此不进发现率的分母**——以前它们照样占分母，一条 1/1=100% 的审计会被两条没有标的的基准行显示成 1/3=33.3%
  （2026-12-17 实测）。「在不在采集名单里」读的是 **`scan_commercial_events.WATCHLIST`**
  ——`deploy/intel/scan_events.sh` 的 `sec_edgar` 步骤拿 `--watchlist` 跑的就是它，不是这里的第二份抄写；
  身份优先按 **CIK** 判，基准条目没带 CIK 才退回 canonical 名字（2026-12-17 改，见 `monitored()`）；
* dev / holdout 分开报——holdout 是没参与调优的企业，它的数字才是真本事。

用法：
    python tools/ops/baseline_audit.py --baseline data/baseline/events_baseline.jsonl --db /srv/medradar/data/radar/radar.db
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events.entity_alias import canonical  # noqa: E402

#: `_detected_key` 里不可解析/缺失的首见时间的占位值：aware，才能和另外那些 aware 的值比较。
_EPOCH = datetime.min.replace(tzinfo=timezone.utc)

#: 我们在采的企业，读的是**唯一那一份名单**：`scan_commercial_events.WATCHLIST`，
#: `deploy/intel/scan_events.sh` 的 `sec_edgar` 步骤（`--watchlist`）跑的就是它。
#:
#: 2026-12-17 改：这里原来写死了一份 10 家的字面量（round 112 的首批名单）。round 122 把名单扩到 40 家之后
#: 它没有跟着变——AxoGen、STAAR Surgical、TransMedics 这些**已经在采**的企业，漏报仍会被判成「未监测该企业」，
#: 也就是把**抽取问题报成覆盖问题**，下一轮会去扩名单而不是去修抽取。名单抄第二份就一定会漂，所以改成从来源读。
#: 与 `build_baseline.COMPANIES` 那 118 家（2026-12-18 由 28 家扩容，EDGAR SIC 3841/3842/3843/3845/3851）
#: 不重叠是设计，不是巧合（CIK 与 canonical 名都不重叠）——`tests/test_baseline_holdout_companies.py` 守着它。

try:  # 直接 `python tools/ops/baseline_audit.py` 跑时 tools/ops 在 sys.path 上
    from scan_commercial_events import WATCHLIST as WATCHED
except ModuleNotFoundError:  # 被当作 `tools.ops.baseline_audit` 导入时
    from tools.ops.scan_commercial_events import WATCHLIST as WATCHED

try:  # 判据只写一份：与 `build_baseline._clean` 用的是同一个模块（见 baseline_targets 的 docstring）
    from baseline_targets import (DEAL_WINDOW_DAYS, ambiguous_deals, clean_target_name, matches_target,
                                 names_a_company, same_deal_rows, target_key)
except ModuleNotFoundError:  # 被当作 `tools.ops.baseline_audit` 导入时
    from tools.ops.baseline_targets import (DEAL_WINDOW_DAYS, ambiguous_deals, clean_target_name,
                                           matches_target, names_a_company, same_deal_rows, target_key)


def _cik(value: object) -> str | None:
    """10 位补零的 CIK；不是数字就 None（不猜）。与 `medradar.intelligence.events.edgar.normalise_cik` 同一形态。"""
    if value in (None, ""):
        return None
    try:
        return f"{int(str(value).lstrip('0') or 0):010d}"
    except ValueError:
        return None


def monitored() -> tuple[set[str], set[str]]:
    """(监测企业的 CIK 集合, 监测企业的 canonical 名集合)。两份都留着：有 CIK 用 CIK，没 CIK 才退回名字。"""
    ciks = {c for c in (_cik(cik) for cik in WATCHED.values()) if c}
    return ciks, {canonical(name) for name in WATCHED}


def miss_reason(row: dict, ciks: set[str], names: set[str]) -> str:
    """漏报原因。**CIK 是权威身份**：基准条目写着 CIK 时按 CIK 判——名字相似但 CIK 不同就是不同的公司，
    不用名字去盖；条目没带 CIK（老行、人工补的行）才退回 canonical 名字比较。"""
    if not row.get("target"):
        return "基准条目无标的名"
    cik = _cik(row.get("cik"))
    if cik is not None:
        return "已监测但未抽出" if cik in ciks else "未监测该企业"
    return "已监测但未抽出" if canonical(row.get("company") or "") in names else "未监测该企业"


def _incomplete(row: dict) -> str | None:
    """基准条目本身缺一边（收购方名或标的名）→ 返回原因；完整 → None。

    `match()` 要求两边都能 canonical 出来，所以这类条目**永远**匹配不上。把它算进漏报是把
    「基准没写」说成「我们没发现」，算进分母是把发现率压成一个假的低数。单独列出，不进分母。
    """
    if not canonical(row.get("target") or ""):
        return "基准条目无标的名"
    if not names_a_company(row.get("target") or ""):
        # 2026-12-18：`the product rights` / `certain real property adjacent` / `by a third party` / `all`
        # 是抽取器剪下来的句子碎片，不是对手方。它们永远匹配不上（没有事件会有一个这样的标的），
        # 所以留在分母里就是把基准自己的缺口报成我们的漏报——实测 11 条基准里有 4 条是这种。
        return "基准条目标的不像公司名"
    if not canonical(row.get("company") or ""):
        return "基准条目无收购方名"
    return None


def group_deals(rows: list[dict]) -> list[list[dict]]:
    """把**同一笔交易的两种写法**并成一组：分母按「笔」算，不按「行」算。

    `data/baseline/events_baseline.jsonl` 里 `Vivasure` 与 `Vivasure Medical Limited`、`View Point` 与
    `View Point Medical` 各占一行——同一笔交易的两种写法，却各占一格分母（2026-12-18 实测：7 条可匹配里
    有 2 对重复，真实是 **5 笔**）。更要紧的是**匹配**：事件库里的标的是 `Vivasure Medical`，短写法那条
    永远对不上，于是同一笔交易被报成「发现 1 次 + 漏报 1 次」。写入时已经不产生这种行了
    （`build_baseline._clean`），但旧文件、手改的行读进来仍会重复计数，所以读的一侧也要并。

    并的判据只有一份，就是 `baseline_targets.same_deal_rows`：同一收购方 + 标的归一后相等或前缀 +
    事件日期相差 ≤60 天（与 `matches` 的匹配窗口同一条规则）。同一家相隔半年以上的两笔真交易并不到一起。
    """
    groups: list[list[dict]] = []
    for row in rows:
        for group in groups:
            first = group[0]
            if same_deal_rows(first.get("company"), first.get("target"), first.get("event_date"),
                              row.get("company"), row.get("target"), row.get("event_date")):
                group.append(row)
                break
        else:
            groups.append([row])
    return groups


def _spellings(group: list[dict]) -> str:
    """一组里出现过的标的写法，去重保序，`Vivasure Medical Limited / Vivasure`。

    组里只有**一个**写法（同一收购方、同一标的名，申报里给了两个日期）时，印名字没有信息量——
    要印的是那两个日期，读者才看得出为什么只有一格分母（实测 3 组，如
    `iRhythm Holdings → Vital Connect（2026-08-05 / 2026-10-05）`）。
    """
    names = [str(row.get("target") or "").strip() for row in group]
    unique = list(dict.fromkeys(name for name in names if name))
    if len(unique) == 1:
        dates = [str(row.get("event_date") or "无日期") for row in group]
        return f"{unique[0]}（{' / '.join(dates)}）"
    return " / ".join(unique)


def _load_baseline(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def _load_events(db: str) -> list[dict]:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=60)
    conn.row_factory = sqlite3.Row
    try:
        # `discovery_phase` 是可选列：最小的/旧的库没有它。缺列时如实留 None 照旧度量，
        # 而不是让整次审计崩掉，也不是默认把它当 live。
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(intel_event)")}
        phase = ", discovery_phase" if "discovery_phase" in columns else ""
        rows = [dict(r) for r in conn.execute(
            "SELECT event_id, event_type, title, event_date, source_published_at, first_detected_at,"
            f" entities_json, source_id{phase} FROM intel_event")]
    finally:
        conn.close()
    for row in rows:
        row.setdefault("discovery_phase", None)
        entities = json.loads(row.get("entities_json") or "[]")
        row["acquirer"] = next((e.get("name") for e in entities if e.get("role") in ("acquirer", "subject", "manufacturer")), "")
        row["target"] = next((e.get("name") for e in entities if e.get("role") == "target"), "")
    return rows


def _hours(published: str | None, detected: str | None) -> float | None:
    """披露到首见的小时数，与 `discovery_latency._hours` 同一口径。

    不截断到 19 个字符：带偏移的值（`2026-12-08T13:14:00+08:00`）那样会丢掉偏移、被读成 UTC，
    正是 `hkex_news` / `news_prnews_health` 那 4 条负时延的成因。naive 值按 UTC。
    """
    if not published or not detected:
        return None
    try:
        start = datetime.fromisoformat(str(published).replace("Z", "+00:00"))
        end = datetime.fromisoformat(str(detected).replace("Z", "+00:00"))
    except ValueError:
        return None
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    return (end - start).total_seconds() / 3600.0


def _phase_of(event: dict) -> str:
    """`live` / `backfill` / `unknown`。缺列或缺值是 unknown——不默认成 live，那是把回填当速度。"""
    value = str(event.get("discovery_phase") or "").strip().lower()
    return value if value in ("live", "backfill") else "unknown"


def _day(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _detected_key(event: dict) -> tuple:
    """排序键：**我们最早把这一对（收购方, 标的）放进台账的时刻**，不可解析的排最后。

    时间是 aware 的（naive 按 UTC，与 `_hours` 同一条规则），否则 aware 与 naive 比较会 TypeError；
    同一时刻（或都不可解析）用 `event_id` 收尾，保证两份完全一样的输入永远给出同一条事件。
    """
    parsed = None
    stamp = event.get("first_detected_at")
    if stamp:
        try:
            parsed = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        except ValueError:
            parsed = None
    if parsed is not None and parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return (parsed is None, parsed or _EPOCH, str(event.get("event_id") or ""))


def matches(baseline: dict, events: list[dict]) -> list[dict]:
    """**所有**匹配上这条基准的事件，按首见时间升序（最早发现的排第一）。

    匹配判据：收购方按 `canonical()` 相等（身份按 CIK/别名表归一），标的按 `baseline_targets.matches_target`
    ——与分母「是不是同一笔」用的是同一套名称归一，不是两张嘴。

    同一个（收购方, 标的）在 ±60 天里出现多于一条事件是常态：一份 8-K 的 `2.01` 一条，
    事后回填的 10-Q 正文又一条。以前 `match()` 直接 `return` 循环里第一条，也就是**由 SQLite 的
    扫描顺序决定**用哪一条量时延——实测（2026-12-17，合成台账两条事件：backfill 1200h 与 live 3h，
    回填那条先插入）：

        发现延迟 live: 没有 live 样本——命中的事件全是 backfill 或相位未知
        backfill（事后回填，量的是补课窗口，不是速度）: 中位 1200.0 小时

    同两条数据换个插入顺序，就是「live 中位 3.0 小时」。目标函数上唯一的那个数不能取决于行序：
    把同一条基准的两条事件都算出来，取**最早首见**的那条——「我们第一次知道这件事」就是发现，
    后面的重复行只是同一件事的第二次记录，不是第二次发现。
    """
    company = canonical(baseline.get("company") or "")
    target = baseline.get("target") or ""
    if not company or not target_key(target):
        return []
    base_day = _day(baseline.get("event_date"))
    found: list[dict] = []
    for event in events:
        if canonical(event.get("acquirer") or "") != company:
            continue
        # 标的名按 `baseline_targets.matches_target` 比（canonical 相等 **或** target_key 相等/前缀），
        # 不是只比 canonical：`the Aliso Building` 与 `Aliso Building`、`Novastep SAS` 与 `Novastep`
        # 是同一家，只按 canonical 精确相等会把发现了的事件报成漏报（2026-12-18 实测 46 行里 8 行）。
        if not matches_target(event.get("target") or "", target):
            continue
        if base_day and _day(event.get("event_date")):
            if abs((_day(event["event_date"]) - base_day).days) > 60:
                continue
        found.append(event)
    return sorted(found, key=_detected_key)


def match(baseline: dict, events: list[dict]) -> dict | None:
    """这一条基准命中的那一条事件——**最早首见**的那条（见 `matches`），没有则 None。"""
    found = matches(baseline, events)
    return found[0] if found else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="baseline_audit")
    parser.add_argument("--baseline", default="data/baseline/events_baseline.jsonl")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    args = parser.parse_args(argv)

    baseline = _load_baseline(Path(args.baseline))
    # 读入一侧也剪一次（与写入共用 `clean_target_name`）：旧文件或手改的行里仍可能留着
    # `privately held Cubicure GmbH`、`Hillrom for a purchase price of $10`、`in September 2020`
    # 这样的标的名。不剪就永远匹配不上事件库，等于把抽取器的噪声记成我们的漏报。
    baseline = [{**row, "_raw_target": row.get("target"), "target": clean_target_name(row.get("target"))}
                for row in baseline]
    try:
        events = _load_events(args.db)
    except sqlite3.Error as error:
        print(f"  说不了：读不到事件库（{type(error).__name__}: {error}）")
        return 3

    ciks, names = monitored()
    incomplete: list[str] = []
    for row in baseline:
        gap = _incomplete(row)
        if gap:
            split = row.get("split") or "holdout"
            # 显示文件里的原串（`by a third party`），不是修剪后的空串——读者要能复核是哪一行。
            shown = (row.get("_raw_target") or row.get("target") or "?")
            incomplete.append(f"{(row.get('company') or '?')[:24]:<26} → {str(shown)[:32]:<34}"
                              f" [{split}] {gap}")
    complete = [row for row in baseline if not _incomplete(row)]
    matchable = len(complete)
    grouped = group_deals(complete)
    # 同一收购方、同一窗口、但标的名不是同一家：机器判不了是同一笔的两种写法（改名）还是两笔交易。
    # 猜了就是编数，所以**不进分母、也不算漏报**，单列出来要人判（判据见 `baseline_targets.ambiguous_deals`）。
    undecided = ambiguous_deals(grouped)
    undecided_ids = {id(group) for cluster in undecided for group in cluster}
    deals = len(grouped) - len(undecided_ids)
    merged_note = (f" · 同一笔交易的两种写法 {matchable - len(grouped)} 组已按一笔算"
                   f"（分母 {deals} 笔）") if len(grouped) != matchable else ""
    undecided_note = (f" · 判不了 {len(undecided_ids)} 笔不进分母（同一收购方、同窗口、不同标的名）"
                      if undecided_ids else "")
    print(f"  基准 {len(baseline)} 条（可匹配 {matchable} · 不完整 {len(incomplete)}，不进分母{merged_note}{undecided_note}）"
          f" · 事件库 {len(events)} 条 · 监测名单 {len(WATCHED)} 家"
          f"（scan_commercial_events.WATCHLIST，同一个 nightly sec_edgar 步骤用的）")
    stats: dict[str, dict[str, int]] = {}
    misses: list[str] = []
    # 相位分桶，和 `discovery_latency.py` 同一规则：live 才是「披露到我们发现」的雷达速度，
    # backfill 量的是我们事后补课补到多远的窗口。两者混成一个中位数，等于把 1,900 条回填的
    # 滞后说成我们的反应速度（生产实测：live 37 / backfill 1,919）。
    latencies: dict[str, list[float]] = {"live": [], "backfill": [], "unknown": []}
    negative: list[tuple[float, dict, dict]] = []
    #: 一条基准在事件库里有不止一条匹配事件的行——取最早首见的那条量时延，其余是同一件事的重复记录。
    ambiguous: list[str] = []
    phased = any(_phase_of(event) in ("live", "backfill") for event in events)

    #: 基准里同一笔交易写了两种标的的行组——按**一笔**进分母（见 `group_deals`）。
    merged: list[str] = []
    for group in grouped:
        if id(group) in undecided_ids:
            continue
        row = group[0]
        split = row.get("split") or "holdout"
        label = _spellings(group) or (row.get("target") or "?")
        bucket = stats.setdefault(split, {"total": 0, "found": 0, "missing": 0})
        bucket["total"] += 1
        if len(group) > 1:
            merged.append(f"{(row.get('company') or '?')[:24]:<26} → {label[:56]:<58}"
                          f" [{split}] {len(group)} 行，按一笔算")
        candidates: list[dict] = []
        seen: set[str] = set()
        for member in group:
            for event in matches(member, events):
                key = str(event.get("event_id") or "")
                if key in seen:
                    continue
                seen.add(key)
                candidates.append(event)
        candidates.sort(key=_detected_key)
        hit = candidates[0] if candidates else None
        if len(candidates) > 1:
            ambiguous.append(f"{(row.get('company') or '?')[:24]:<26} → {label[:56]:<58}"
                             f" [{split}] {len(candidates)} 条匹配事件，取最早首见 "
                             f"{str(hit.get('event_id'))[:16]} @ {str(hit.get('first_detected_at'))[:19]}")
        if hit:
            bucket["found"] += 1
            hours = _hours(hit.get("source_published_at"), hit.get("first_detected_at"))
            # 负时延是时钟不一致（我们先看见、它后被发布），**不是速度**。以前这里把负值钳到 0
            # 再放进中位数：−6h 的 bug 被折成 0h，一次时钟错误就记成"瞬时发现"。
            # 与 `discovery_latency.py` 同一规则：排除在中位数之外，单独列出并印出条数。
            if hours is None:
                pass
            elif hours < 0:
                negative.append((hours, row, hit))
            else:
                latencies[_phase_of(hit)].append(hours)
            continue
        bucket["missing"] += 1
        why = miss_reason(row, ciks, names)
        misses.append(f"{(row.get('company') or '?')[:24]:<26} → {label[:32]:<34} [{split}] {why}")

    print("\n  发现率（按来源集合，分母 = 可匹配的基准条目，不含基准不完整的行）:")
    if not stats:
        print("    没有可匹配的基准条目——发现率无法计算（基准不完整的行见下方）")
    for split, bucket in sorted(stats.items()):
        if not bucket["total"]:
            print(f"    {split:<8} 没有可匹配的基准条目——发现率无法计算")
            continue
        rate = bucket["found"] / bucket["total"] * 100
        print(f"    {split:<8} {bucket['found']:>2}/{bucket['total']:<3} = {rate:5.1f}%")

    def _latency_line(label: str, values: list[float]) -> str:
        ordered = sorted(values)
        return (f"  {label}: 中位 {median(ordered):.1f} 小时 · 最短 {ordered[0]:.1f}"
                f" · 最长 {ordered[-1]:.1f} · 样本 {len(ordered)}")

    if not any(latencies.values()):
        print("\n  发现延迟: 没有可计算的样本（命中事件缺少披露时间或首见时间）")
    elif not phased:
        # 库里没有 discovery_phase 列：给不出区分就照旧报一个数，并写明它没有分相位。
        print("\n" + _latency_line("发现延迟（库内无 discovery_phase 列，未分相位）", latencies["unknown"]))
    else:
        print()
        if latencies["live"]:
            print(_latency_line("发现延迟 live（披露到首见，雷达自己的速度）", latencies["live"]))
        else:
            print("  发现延迟 live: 没有 live 样本——命中的事件全是 backfill 或相位未知")
        if latencies["backfill"]:
            print(_latency_line("backfill（事后回填，量的是补课窗口，不是速度）", latencies["backfill"]))
        if latencies["unknown"]:
            print(_latency_line("相位未知（未计入以上两列）", latencies["unknown"]))

    if negative:
        print(f"\n  **负时延 {len(negative)} 条**（我们先看见、它后被发布）——时钟不一致，"
              f"已排除在发现延迟的中位数之外：")
        for hours, row, hit in sorted(negative, key=lambda item: item[0])[:20]:
            print(f"    {hours:>7.2f}h  {(row.get('company') or '?')[:24]:<26} → {(row.get('target') or '?')[:30]:<32}"
                  f" 发布 {str(hit.get('source_published_at'))[:19]} 看见 {str(hit.get('first_detected_at'))[:19]}")

    if misses:
        print(f"\n  漏报 {len(misses)} 条（含原因）:")
        for line in misses[:20]:
            print(f"    {line}")
        if len(misses) > 20:
            print(f"    … 另有 {len(misses) - 20} 条")

    if ambiguous:
        print(f"\n  {len(ambiguous)} 条基准在事件库里有多个匹配事件（按**最早首见**的那条量时延，"
              f"重复记录不算第二次发现）:")
        for line in ambiguous[:20]:
            print(f"    {line}")
        if len(ambiguous) > 20:
            print(f"    … 另有 {len(ambiguous) - 20} 条")

    if merged:
        print(f"\n  同一笔交易的两种写法 {len(merged)} 组（按**一笔**进分母，不重复计数，也不把短写法报成漏报）:")
        for line in merged[:20]:
            print(f"    {line}")

    if undecided_ids:
        print(f"\n  判不了的交易 {len(undecided_ids)} 笔（同一收购方、事件日期相差 ≤{DEAL_WINDOW_DAYS} 天、"
              f"标的名不是同一家；机器判不了是同一笔的两种写法还是两笔交易，"
              f"**不进发现率分母**，也不算我们的漏报，需人判）:")
        lines = []
        for cluster in undecided:
            for group in cluster:
                row = group[0]
                split = row.get("split") or "holdout"
                label = _spellings(group) or (row.get("target") or "?")
                lines.append(f"{(row.get('company') or '?')[:24]:<26} → {label[:56]:<58}"
                             f" [{split}] {row.get('event_date') or '无日期'}")
        for line in lines[:20]:
            print(f"    {line}")
        if len(lines) > 20:
            print(f"    … 另有 {len(lines) - 20} 条")

    if incomplete:
        print(f"\n  基准不完整 {len(incomplete)} 条（缺收购方名、缺标的名，或标的名不像公司名；匹配不上，"
              f"**不计入发现率分母**，也不是我们的漏报）:")
        for line in incomplete[:20]:
            print(f"    {line}")
        if len(incomplete) > 20:
            print(f"    … 另有 {len(incomplete) - 20} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
