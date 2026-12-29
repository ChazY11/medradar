#!/usr/bin/env python3
"""数据源注册表：按指令 §6 的生命周期状态，用**实测**判定每个来源处在哪一步。

    DISCOVERED → VERIFIED → IMPLEMENTED → CONNECTED → OPERATIONAL
                                        ↘ DEGRADED / BLOCKED / RETIRED

判定规则（写死在这里，避免"自我感觉良好"）：

* **OPERATIONAL**：最近一次成功 + 观测数 > 0 + **本次运行有事件产出**；
* **CONNECTED**：最近一次成功 + 观测数 > 0，但没有事件产出（采到了，还没抽出情报）；
* **DEGRADED**：曾经成功过，但连续失败 ≥ 2，或最近成功已超过预期的两倍；
* **BLOCKED**：注册了但从未成功过，且记录到失败原因；
* **IMPLEMENTED**：代码在，但没有注册进台账、也没有观测（写完不等于采到）。

用法（服务器上）：
    python tools/ops/source_registry.py
    python tools/ops/source_registry.py --json
"""
from __future__ import annotations

import argparse
import os
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

RADAR_DB = "/srv/medradar/data/radar/radar.db"

#: 六大情报网络（指令 §3）与它们已声明接入的来源。缺口就是这里空着的行。
# 第 285 轮：这份映射的**唯一来源**搬到产品侧（`medradar/radar/source_health.py`），
# 因为 `/sources` 要用它说「这条死源让哪块能力变空」，而页面只能读产品侧代码。
# 运维工具反过来引用产品实现——单一来源，不再各存一份。
from medradar.radar.source_health import NETWORKS  # noqa: E402  (re-export, 旧调用点不变)

#: 事件扫描器实际覆盖的来源（round 111-112 建的）。它不在台账里，因为还写 JSONL 而不是 radar.db。
EVENT_SOURCES = {
    "news_mpo": {
        "adapter": "medradar/intelligence/events/rss_media.py + tools/ops/scan_rss_media.py",
        "covers": "MPO Magazine RSS → B 网络（器械制造/设计媒体，feed 本身只谈器械）",
        "evidence": "round 177 实测：feed 200、10 条条目全部收（device_only 不再按标题器械词过滤）；"
                    "pubDate 是真实发布时间",
    },
    "news_odt": {
        "adapter": "medradar/intelligence/events/rss_media.py + tools/ops/scan_rss_media.py",
        "covers": "Orthopedic Design & Technology RSS → B 网络（骨科器械媒体）",
        "evidence": "round 177 实测：feed 200、10 条条目全部收；样本含「J&J 的 DePuy Synthes 拆分」",
    },
    "news_devicetalks": {
        "adapter": "medradar/intelligence/events/rss_media.py + tools/ops/scan_rss_media.py",
        "covers": "DeviceTalks RSS → B 网络（器械行业访谈/产业动态）",
        "evidence": "round 176 实测：feed 200、3 条条目；过滤后 2 条（Olympus Endotherapy GM、Zimmer Biomet AI/robotics）",
    },
    "cninfo_announcements": {
        "adapter": "medradar/intelligence/events/cninfo.py + tools/ops/scan_cninfo.py",
        "covers": "巨潮资讯网 A 股公告 → A 网络里第一条中国来源（SEC 美国、披露易香港之外）",
        "evidence": "round 174 实测：POST cninfo hisAnnouncement/query，2.5 个月全站 12,057 条；"
                    "searchkey=医疗器械 命中 391 条；60 天窗口收 31 条器械公告（康泰医学注册证变更、"
                    "东方生物获注册证、圣湘生物、乐心股份、浩欧博），其中 live 5 条；"
                    "announcementTime 是交易所披露时间，所以这条车道能算延迟",
    },
    "bfarm_fsn": {
        "adapter": "medradar/intelligence/events/field_notices.py · BfArM RSS",
        "covers": "德国器械现场安全通告，德英文按同一监管编号合并",
        "evidence": "2026-12-12 只读回放，40 条语言版本对应 24 个通告编号；列表发布时间不等于企业行动时间",
    },
    "mhra_fsn": {
        "adapter": "medradar/intelligence/events/field_notices.py · GOV.UK Content API",
        "covers": "英国 MHRA 周报内的逐项现场安全通告，按 MHRA reference 归并",
        "evidence": "2026-12-12 只读回放，3 期周报 30 个编号；发布时间指周报上线时间",
    },
    "fda_device_alerts": {
        "adapter": "medradar/intelligence/events/field_notices.py · FDA 医疗器械专页",
        "covers": "FDA 早期警示和召回确认通告，按专页区分状态，与召回产品记录分别计数",
        "evidence": "2026-12-12 只读回放，近 21 天列表中 2 条早期警示和 9 条召回确认通告；仅有日期",
    },
    "ansm_alerts": {
        "adapter": "medradar/intelligence/events/field_notices.py · ANSM actualités catégorie 94",
        "covers": "法国 ANSM 医疗器械/IVD 监管决定（暂停、撤回、限制使用、废止等），按 /actualites/<slug> 归并",
        "evidence": "2026-12-29 tc 实测：分类 94 共 47 条 4 页（2017-03-14..2026-04-30），14 条/页；"
                    "列表 PUBLIÉ LE 为发布日期，标题中的决定日期不是发布日期，不从标题推断事故或企业身份",
    },
    "medwatch_alerts": {
        "adapter": "medradar/intelligence/events/field_notices.py · FDA MedWatch Safety Alerts RSS",
        "covers": "MedWatch RSS 中独有的器械安全通讯与医护人员信（排除已被 fda_device_alerts 覆盖的早期警示/召回页，及食品药品通用召回）",
        "evidence": "2026-12-29 tc 实测 20 条：15 条与生产已有 fda_device_alerts 链接重合，3 条为通用召回，"
                    "2 条独有器械条目（Shark CryoGlow LED 面罩安全通讯、输液泵输液管医护人员信）；pubDate 真实时刻",
    },
    "mhra_alerts": {
        "adapter": "medradar/intelligence/events/mhra.py + tools/ops/scan_mhra.py",
        "covers": "英国 MHRA 医疗器械安全通告 → C 网络里第一条非美国来源",
        "evidence": "round 170 实测：GOV.UK 搜索 API 3,225 条 MHRA 结果（1,479 条 medical_safety_alert、"
                    "724 条与 device 相关）；首轮 60 天窗口 观测 11 · 事件 10 · live 1（最新 2026-12-08）；"
                    "时间戳是 GOV.UK 的 public_timestamp，真实发布时间",
    },
    "uspto_patents": {
        "adapter": "medradar/intelligence/events/patents_events.py + tools/ops/scan_patents.py",
        "covers": "专利授权 → E 知识产权事件：谁被授予了什么专利、什么时候",
        "evidence": "round 162 实测：参考库 990 件授权（2005–2026，最新 2026-09-09），其中 958 件有**真受让人**"
                    "（assignee_type='applicant'）；另 1,366 行 assignee_type='query_matched' 是**我们的检索词**、"
                    "不是权利人，全部排除——否则这份雷达会说 Medtronic 拥有 Salix 的肝性脑病专利",
    },
    "nih_reporter": {
        "adapter": "medradar/intelligence/events/research.py + tools/ops/scan_research.py",
        "covers": "NIH RePORTER 资助记录 → D 网络事件：谁拿到钱、做什么器械方向、金额多少",
        # round 128 实测：800 条观测里 126 条题目点明器械，去重 80 条入库（新增 76）。
        # 必须同时说清限制：题目没提器械的项目会被漏掉，这个过滤器不是全覆盖。
        "evidence": "round 128 实测：入库 80 条（MIT 脑机接口电极 $489k、UCSD 神经影像 $1.22M、VA 多导睡眠 $0 未公布金额）；"
                    "673 条题目未提器械被过滤——是过滤，不是没有",
    },
    "hkex_news": {
        "adapter": "medradar/intelligence/events/hkex.py + tools/ops/scan_hkex.py",
        "covers": "港交所披露易：中国械企中文原始公告（微创、威高、启明、沛嘉、归创通桥等 10 家）",
        "evidence": "round 118 实测：歸創通橋 建議收購目標公司股權（11-26）、啟明醫療 認購新股及可轉債（09-10/09-14/11-23）",
    },
    "openfda_510k": {
        "adapter": "medradar/intelligence/events/regulatory.py + tools/ops/scan_regulatory.py",
        "covers": "FDA 510(k) 清关增量（含中国厂商进入美国市场）",
        "evidence": "round 117 实测：Masimo / K2M / 青岛未来医疗 / 深圳益彩 / 深圳健超 的 510(k) 清关",
    },
    "openfda_recall": {
        "adapter": "medradar/intelligence/events/regulatory.py + tools/ops/scan_regulatory.py",
        "covers": "FDA 召回增量",
        "evidence": "round 117 实测：Merit Medical 召回（2026-11-30，前沿 2026-12-02）",
    },
    "openfda_maude": {
        "adapter": "medradar/intelligence/events/regulatory.py + tools/ops/scan_regulatory.py",
        "covers": "FDA MAUDE 不良事件增量",
        "evidence": "round 117 实测：90 天窗口有数据，前沿 2026-10-06",
    },
    "news_medtechdive": {
        "adapter": "medradar/intelligence/events/news_rss.py + tools/ops/scan_news_leads.py",
        "covers": "MedTech Dive 行业新闻 RSS（线索层，置信度 ≤0.5）",
        "evidence": "round 116 实测：波士顿科学 IVL 导管获批、雅培 LAA 封堵器获批",
    },
    "news_mdo": {
        "adapter": "medradar/intelligence/events/news_rss.py + tools/ops/scan_news_leads.py",
        "covers": "Medical Design & Outsourcing RSS（线索层）",
        # 第 301 轮：这个源在 `source_state` 里没有行，于是被「一律 6 小时」判成停摆 16 小时。
        # 它的实际节奏由 `news` 这一步决定（`feeds.py` 记录过 8 天的观测节奏）。显式声明后，
        # 检查器按 2×24 小时判——不是放宽，是用对尺子。
        "cadence_hours": 24,
        "evidence": "round 116 实测：Velosity 完成收购 Lucid、nPhase 发布平台",
    },
    "news_prnews_health": {
        "adapter": "medradar/intelligence/events/news_rss.py + tools/ops/scan_news_leads.py",
        "covers": "PR Newswire 健康类 RSS（企业新闻稿，线索层）",
        "evidence": "round 116：可达（20 item），本轮未抽出交易标题",
    },
    "sec_edgar": {
        "adapter": "medradar/intelligence/events/edgar.py + tools/ops/scan_commercial_events.py",
        "covers": "10 家美国上市械企的 8-K/10-Q/10-K/6-K/20-F",
        "evidence": "round 112 实测：50 处命中 → 48 条事件（含 Scivita signed→completed 状态史）",
    }
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _age_hours(stamp: str | None) -> float | None:
    if not stamp:
        return None
    try:
        moment = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return (_now() - moment).total_seconds() / 3600.0


#: 源明确说"不"的信号。这类失败**不会因为重试变好**：403 是拒绝自动访问，401 是要凭据。
#: 实测 2026-12-08：`draeger_official` 连续失败 **565** 次（403 Refused），`openalex` **16** 次
#: （401 CredentialRequired），而台账把两者都记成 DEGRADED——那不是真相：DEGRADED 的意思是
#: "曾经能用、覆盖在变旧"，而这两个是"永远不可能靠重试恢复"。一个永不恢复的源应当记 BLOCKED 并说清缺什么。
_PERMANENT_REFUSALS = (
    ("403", "被拒绝（HTTP 403）：源不接受自动访问"),
    ("refused", "被拒绝：源不接受自动访问"),
    ("401", "需要凭据（HTTP 401）"),
    ("credential", "需要凭据"),
    ("unauthorized", "需要凭据"),
)


def _permanent_refusal(row: dict) -> str | None:
    message = str(row.get("last_failure_message") or "").lower()
    if not message:
        return None
    for token, reason in _PERMANENT_REFUSALS:
        if token in message:
            return reason
    return None


def latest_event_age_hours(db: str) -> dict[str, float]:
    """每个源**最新一条事件**距今多少小时。取不到日期的源不出现在结果里。

    为什么不用「本次运行产出条数」：那个数无法区分「从上游取到新的」与「从本地旧表重发」。
    `source_published_at`（或 `event_date`）才是情报的新鲜度。
    """
    from datetime import datetime, timezone

    try:
        connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = connection.execute(
            "SELECT source_id, MAX(COALESCE(source_published_at, event_date)) "
            "FROM intel_event GROUP BY source_id").fetchall()
        connection.close()
    except sqlite3.Error:
        return {}
    now = datetime.now(timezone.utc)
    ages: dict[str, float] = {}
    for source_id, newest in rows:
        if not newest:
            continue
        text = str(newest)[:19].replace("T", " ")
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                moment = datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            ages[str(source_id)] = max(0.0, (now - moment).total_seconds() / 3600.0)
            break
    return ages


def event_cadence(db: str) -> dict[str, tuple[float, int]]:
    """每个源的**实测发布节拍**：(不同事件日期的中位间隔天, 日期个数)。

    为什么不用 `source_state.cadence_hours`：那是**我们多久扫一次**，不是**上游多久出一条**。
    两者差一个数量级时（health_canada 我们每天扫、它 85 天才有一条），用它判新鲜必然误报。
    """
    import statistics
    from datetime import date

    try:
        connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = connection.execute(
            "SELECT source_id, substr(COALESCE(source_published_at, event_date), 1, 10) d "
            "FROM intel_event WHERE d IS NOT NULL AND d != '' GROUP BY source_id, 2").fetchall()
        connection.close()
    except sqlite3.Error:
        return {}

    grouped: dict[str, set[str]] = {}
    for source_id, day in rows:
        grouped.setdefault(str(source_id), set()).add(str(day))

    out: dict[str, tuple[float, int]] = {}
    for source_id, days in grouped.items():
        stamps = sorted(date.fromisoformat(d) for d in days if len(d) == 10)
        if len(stamps) < 2:
            out[source_id] = (0.0, len(stamps))
            continue
        gaps = [(stamps[i + 1] - stamps[i]).days for i in range(len(stamps) - 1)]
        out[source_id] = (float(statistics.median(gaps)), len(stamps))
    return out


def latest_event_date(db: str) -> dict[str, str]:
    """每个源**我们库里最新的事件日期**（用于和上游对照）。"""
    try:
        connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = connection.execute(
            "SELECT source_id, MAX(COALESCE(source_published_at, event_date)) "
            "FROM intel_event GROUP BY source_id").fetchall()
        connection.close()
    except sqlite3.Error:
        return {}
    return {str(source_id): str(newest)[:10] for source_id, newest in rows if newest}


def observation_year_profile(db: str, *, recent_years: int = 2) -> dict[str, tuple[int, int, str]]:
    """每个源的 observation 覆盖画像：`(总条数, 近 N 年条数, 最新事件年)`。

    ENG-252 实测为什么需要它：`openfda_maude` 在 `intel_event` 里有 83 条、最新 2026-10-11，
    看事件表一切正常；而 `observation` 的 33,643 条里 **90% 是 2014 年及以前**。
    只看事件表/`max(date)` 完全看不到这件事——「一个数在对错的题目上」的又一例。
    """
    import datetime as _dt

    cutoff = f"{_dt.date.today().year - recent_years}-01-01"
    try:
        connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            rows = connection.execute(
                "SELECT source, COUNT(*), "
                "       SUM(CASE WHEN event_at >= ? THEN 1 ELSE 0 END), "
                "       MAX(substr(event_at, 1, 4)) "
                "FROM observation WHERE event_at IS NOT NULL AND event_at <> '' "
                "GROUP BY source", (cutoff,)).fetchall()
        finally:
            connection.close()
    except sqlite3.Error:
        return {}
    return {str(source): (int(total or 0), int(recent or 0), str(newest or ""))
            for source, total, recent, newest in rows}


def upstream_latest_dates() -> dict[str, str]:
    """读 `upstream_latest.py` 写的缓存；没有缓存就返回空（判定退回按节拍算）。"""
    import json

    root = Path(os.environ.get("MEDRADAR_RADAR_DIR", "/srv/medradar/data/radar"))
    try:
        raw = json.loads((root / "cache" / "upstream_latest.json").read_text(encoding="utf-8") or "{}")
    except (OSError, json.JSONDecodeError):
        return {}
    out: dict[str, str] = {}
    for source_id, entry in raw.items():
        if isinstance(entry, dict) and entry.get("latest"):
            out[str(source_id)] = str(entry["latest"])[:10]
    return out


def classify(row: dict, *, produced_events: bool,
             bulk_total: int | None = None,
             bulk_recent: int | None = None,
             bulk_newest_year: str = "",

             event_age_hours: float | None = None,
             expected_gap_days: float | None = None,
             distinct_dates: int = 0,
             our_latest: str | None = None,
             upstream_latest: str | None = None) -> tuple[str, str]:
    """(状态, 依据)。依据必须能被别人复核。"""
    observations = int(row.get("observations_total") or 0)
    failures = int(row.get("consecutive_failures") or 0)
    refusal = _permanent_refusal(row)
    if refusal:
        # 「连续失败 565 次」会让读者以为我们在猛敲。实测 2026-12-08：draeger 的重试间隔是**每天一次**
        # （失败记录 07:42/07:44/07:49 逐日），565 因此是 565 天，不是 565 次连击。
        # 一个数字必须连带说明它的节拍，否则它读起来就是另一个意思。
        last_attempt = row.get("last_failure_at") or row.get("last_checked_at")
        since = _age_hours(last_attempt)
        pace = f"最近一次 {since:.1f} 小时前" if since is not None else "最近一次时间未知"
        return "BLOCKED", (f"{refusal}；{pace}，累计失败 {failures} 次（按节拍重试，不是连击）；"
                           f"已有观测 {observations:,} 条——历史数据还在，只是不再增长")
    last_success = row.get("last_success_check_at") or row.get("first_success_at")
    cadence = float(row.get("cadence_hours") or 24)
    age = _age_hours(last_success)

    # 实测（round 113）：`source_state.observations_total` 全是 0，而 `observation` 表里有 25,974 条 openfda_maude。
    # 那一列从来没被更新过——用它判断覆盖，会把"采过 2.6 万条"的源说成"没采到"。所以观测数一律现查 `observation`。
    if not last_success:
        if failures and observations == 0:
            return "BLOCKED", f"从未成功，连续失败 {failures} 次：{(row.get('last_failure_message') or '')[:60]}"
        if failures:
            # 有历史数据但现在取不到：DEGRADED 比 BLOCKED 更准确——它曾经工作过，覆盖正在变旧。
            return "DEGRADED", f"有 {observations:,} 条历史观测，但连续失败 {failures} 次，覆盖正在变旧"
        return "IMPLEMENTED", "代码/注册在，但没有观测，也没有成功记录"
    if failures >= 2:
        return "DEGRADED", f"连续失败 {failures} 次（最近成功 {age:.1f} 小时前）"
    if age is not None and age > cadence * 2 + 6:
        return "DEGRADED", f"最近成功 {age:.1f} 小时前，超过预期周期 {cadence:.0f}h 的两倍"
    # 第 217 轮：**先问「是否追平上游」，再问「距今多久」**。
    # 起因（ENG-215 实测）：openfda_510k 判 DEGRADED（10 天），而上游 decision_date 最新也是
    # 2026-11-29，我们库里同样是 2026-11-29——追平了。FDA 的 510(k)/PMA 是**成批公布**的：
    # 一批几十条、然后一周多空档，中位间隔算出 1 天、窗口 4 天，批间空档就判陈旧。
    # 对这类源，正确的问句是「我们有没有上游最后一个记录」，不是「距今多久」。
    # ENG-252：**先问覆盖率，再问最新一条**。
    # 反例：maude 有 33,643 条 observation，`max(event_at)=2026-10-29` 看着正常，
    # 但近两年只有 10%，90% 停在 2014 年及以前。上一轮之前这个数是 **0 条**，
    # 而看事件表/最大日期完全发现不了。所以：有大量历史数据但**近两年一条都没有**，判 DEGRADED。
    if bulk_total and bulk_total >= 1000 and bulk_recent == 0:
        where = f"，主数据停在 {bulk_newest_year} 年" if bulk_newest_year else ""
        return "DEGRADED", (f"有 {bulk_total:,} 条观测，但近两年 0 条{where}——"
                            f"这是**回填没扫到近年**，不是上游没有新数据")

    if our_latest and upstream_latest and str(our_latest)[:10] >= str(upstream_latest)[:10]:
        return "OPERATIONAL", (f"已追平上游（我们 {str(our_latest)[:10]} · 上游 {str(upstream_latest)[:10]}）"
                               f"——上游自己没有更新的记录，不是我们漏采")

    if produced_events:
        # 第 203 轮：OPERATIONAL 不能只要求「有事件」，还要要求**事件是新的**。
        # 反例实测：uspto_patents 每轮都产出 20 条，但那些行来自一张 91 天没更新的本地表
        # （`bulk_patent` 最新 2026-09-09，上游 google_patents 已 297 次 503、patentsview DNS 不通），
        # 于是它每轮都通过「本次运行产出事件」这一条，被判 OPERATIONAL。
        # **这正是「回填当实时」**：看着健康，实际冻结。新鲜窗取 `max(cadence*3, 72h)`——
        # 专利按周出、监管按天出，窗口比周期宽三倍仍能抓住「按月不动」的源。
        # 第 213 轮：窗口改成**该源实测的发布节拍**，而不是扫描周期。
        # 试算（docs/radar/FRESHNESS_DRYRUN_212.md）证明固定 72h 会冤枉周更/月更的源：
        # health_canada 85 天节拍、6 天前有数据，却被判 DEGRADED；而 maude 1 天节拍、60 天没数据，
        # 换窗口后依然是 DEGRADED。**误报消失，真问题留下。**
        if distinct_dates < 3 or not expected_gap_days:
            return "UNMEASURED", (f"只有 {distinct_dates} 个不同的事件日期，算不出发布节拍——"
                                  f"既不能算健康，也不能算坏；任务变成「先积累到 3 个日期」")
        # 第 214 轮定清边界：窗口含**一天宽限**，并且判定用 `>`（等于窗口算新鲜）。
        # 起因：openfda_recall 节拍 1 天 → 窗口 7 天，而它最新事件恰好 7–8 天前，卡在同一条线两侧，
        # 一次跑判 OPERATIONAL、下一次判 DEGRADED。**边界模糊的状态牌没有意义**——它会让
        # 「今天覆盖 4/6、明天 3/6」变成噪声。宽限一天，是因为日期精度只到天。
        window = (max(expected_gap_days * 3, 7.0) + 1.0) * 24.0
        if event_age_hours is None:
            return "OPERATIONAL", f"观测 {observations:,} 条，且本次运行产出事件（事件日期未取到，无法核对新鲜度）"
        if event_age_hours > window:
            return "DEGRADED", (f"有 {observations:,} 条观测，但事件最新一条在 {event_age_hours / 24:.0f} 天前，"
                                f"超过新鲜窗 {window:.0f}h——**产出的可能是旧快照，不是新披露**")
        return "OPERATIONAL", (f"观测 {observations:,} 条，且最新事件在 {event_age_hours:.0f} 小时内"
                               f"（按实测节拍 {expected_gap_days:.0f} 天算，窗口 {window / 24:.0f} 天）")
    return "CONNECTED", f"观测 {observations:,} 条，但没有产出事件"


def observation_counts(db: str) -> dict[str, int]:
    """每个来源真实的观测条数（现查，不信 `source_state` 里那列）。"""
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=120)
    try:
        return {str(row[0]): int(row[1]) for row in
                conn.execute("SELECT source, COUNT(*) FROM observation GROUP BY 1")}
    finally:
        conn.close()


def event_counts(db: str) -> dict[str, int]:
    """事件库里每个来源产出了多少条事件（表不存在 = 0，不是错误）。"""
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=60)
    try:
        return {str(row[0]): int(row[1]) for row in
                conn.execute("SELECT source_id, COUNT(*) FROM intel_event GROUP BY 1")}
    except sqlite3.Error:
        return {}
    finally:
        conn.close()


def load_sources(db: str) -> list[dict]:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=60)
    conn.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in conn.execute(
            "SELECT source_id, label, cadence_hours, access_state, access_reason, enabled, "
            "observations_total, consecutive_failures, last_success_check_at, first_success_at, "
            "last_failure_at, last_failure_message, last_observed_update_at, last_run_outcome "
            "FROM source_state ORDER BY source_id")]
    finally:
        conn.close()
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="source_registry", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", default=RADAR_DB)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        rows = load_sources(args.db)
    except sqlite3.Error as error:
        print(f"  说不了：读不到台账（{type(error).__name__}: {error}）")
        return 3

    real_counts = observation_counts(args.db)
    for row in rows:
        row["observations_total"] = real_counts.get(str(row["source_id"]), 0)
    real_events = event_counts(args.db)
    event_ages = latest_event_age_hours(args.db)
    cadences = event_cadence(args.db)
    ours_latest = latest_event_date(args.db)
    upstreams = upstream_latest_dates()
    # ENG-252：observation 的年度画像——事件表看不见的那一半事实。
    profiles = observation_year_profile(args.db)
    by_id = {str(row["source_id"]): row for row in rows}
    registry: list[dict] = []
    for source_id, row in by_id.items():
        # 覆盖率必须走映射：适配器按族抓（openfda_device），抽取器按通道发（openfda_510k/pma）。
        # 直接用 source_id 查事件表会得出「6,945 条观测、0 条事件」的假缺口（2026-12-10 生产实测）。
        event_targets = event_sources_for(source_id)
        mapped_events = sum(real_events.get(target, 0) for target in event_targets)
        row["event_sources"] = list(event_targets)
        row["events_via_mapping"] = mapped_events
        row["observation_source_mapped"] = event_targets != (source_id,)
        produced = source_id in EVENT_SOURCES or mapped_events > 0
        gap_days, distinct = cadences.get(source_id, (0.0, 0))
        bulk_total, bulk_recent, bulk_newest = profiles.get(source_id, (None, None, ""))
        state, why = classify(row, produced_events=produced,
                              bulk_total=bulk_total, bulk_recent=bulk_recent,
                              bulk_newest_year=bulk_newest,
                              event_age_hours=event_ages.get(source_id),
                              expected_gap_days=gap_days, distinct_dates=distinct,
                              our_latest=ours_latest.get(source_id),
                              upstream_latest=upstreams.get(source_id))
        registry.append({
            "source_id": source_id,
            "label": row.get("label") or "",
            "cadence_hours": row.get("cadence_hours"),
            "observations": int(row.get("observations_total") or 0),
            "last_success": row.get("last_success_check_at") or row.get("first_success_at"),
            "last_failure": row.get("last_failure_at"),
            "failures": int(row.get("consecutive_failures") or 0),
            "state": state,
            "why": why,
            "events": bool(produced),
            "event_rows": real_events.get(source_id, 0),
        })

    # 事件扫描器覆盖、但不在台账里的来源（SEC），单独列出，避免"不在台账 = 不存在"
    for source_id, info in EVENT_SOURCES.items():
        if source_id in by_id:
            continue
        registry.append({
            "source_id": source_id, "label": "SEC EDGAR 申报正文（事件扫描器）",
            "cadence_hours": None, "observations": None, "last_success": None,
            "last_failure": None, "failures": 0,
            # 有事件库里的行才算 OPERATIONAL；"扫描器存在"只值 CONNECTED。
            "state": "OPERATIONAL" if real_events.get(source_id, 0) > 0 else "CONNECTED",
            "why": ((f"事件库 {real_events.get(source_id, 0)} 条 · " + info["evidence"])
                    if real_events.get(source_id, 0) else info["evidence"]),
            "events": True, "event_rows": real_events.get(source_id, 0),
            "adapter": info["adapter"], "covers": info["covers"],
        })

    counts: dict[str, int] = {}
    for item in registry:
        counts[item["state"]] = counts.get(item["state"], 0) + 1

    if args.json:
        print(json.dumps({"sources": registry, "counts": counts, "networks": NETWORKS},
                        ensure_ascii=False, indent=2))
        return 0

    print(f"  数据源 {len(registry)} 个 · " + " · ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    print()
    print(f"    {'来源':<22}{'状态':<13}{'观测':>9}{'事件':>6}  {'最近成功':<17}{'依据'}")
    for item in sorted(registry, key=lambda r: (r["state"] != "OPERATIONAL", r["source_id"])):
        obs = "—" if item["observations"] is None else f"{item['observations']:,}"
        last = (item["last_success"] or "—")[:16]
        events = item.get("event_rows") or 0
        print(f"    {item['source_id'][:21]:<22}{item['state']:<13}{obs:>9}{events:>6}  {last:<17}{item['why'][:52]}")

    print()
    print("  六大网络的覆盖（空 = 该网络今天没有可产出情报的来源）:")
    present = {item["source_id"] for item in registry}
    for network, sources in NETWORKS.items():
        live = [s for s in sources if s in present]
        states = {s: next(i["state"] for i in registry if i["source_id"] == s) for s in live}
        operational = [s for s, state in states.items() if state == "OPERATIONAL"]
        marker = "覆盖" if operational else ("有源但无事件" if live else "**空白**")
        print(f"    {network:<14} {marker:<10} " + ("、".join(f"{s}({states[s]})" for s in live) if live else "—"))

    gaps = [name for name, sources in NETWORKS.items()
            if not any(next((i["state"] for i in registry if i["source_id"] == s), None) == "OPERATIONAL" for s in sources)]
    print()
    print(f"  今天能产出情报的网络 {len(NETWORKS) - len(gaps)}/{len(NETWORKS)}；缺口：" + ("、".join(gaps) if gaps else "无"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#: 观测名 → 事件名。**适配器按"族"抓取，抽取器按"通道"发事件**，两者命名不同。
#:
#: 2026-12-10 在生产的 radar.db 上实测：
#:
#:     observation(source=openfda_device) 6,945 条
#:     intel_event(source_id=openfda_510k)   310 条
#:     intel_event(source_id=openfda_pma)    221 条
#:
#: 直接拿这两个名字对比，会得出「openfda_device 有 6,945 条观测、**0 条事件**」的结论，
#: 进而去做一条根本不缺的「device 事件车道」。**那就是一个数在对错的题目上**：
#: 观测在适配器名下，事件在抽取器名下，缺的是**映射**，不是**能力**。
#: 所以把映射写在代码里，让任何覆盖率判断都必须经过它。
EVENT_SOURCES_BY_OBSERVATION: dict[str, tuple[str, ...]] = {
    "openfda_device": ("openfda_510k", "openfda_pma"),
}


def event_sources_for(observation_source: str) -> tuple[str, ...]:
    """某个观测源的事件应当记在哪些 source_id 名下。未列出的默认同名。"""
    return EVENT_SOURCES_BY_OBSERVATION.get(observation_source, (observation_source,))


def observation_event_coverage(db: str) -> list[dict]:
    """每个观测源的覆盖率，**按映射后的名字**统计，并显式标出是否真的缺事件。

    返回每行：observations / events / event_sources / phantom_gap。
    `phantom_gap=False` 且 `observations>0` 说明这一源是有事件的，别再去做「补车道」。
    """
    import sqlite3

    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        observations = dict(con.execute(
            "SELECT source, COUNT(*) FROM observation GROUP BY 1").fetchall())
        events = dict(con.execute(
            "SELECT source_id, COUNT(*) FROM intel_event GROUP BY 1").fetchall())
    finally:
        con.close()

    rows: list[dict] = []
    for source, observed in sorted(observations.items(), key=lambda item: -item[1]):
        targets = event_sources_for(source)
        produced = sum(events.get(target, 0) for target in targets)
        rows.append({
            "observation_source": source,
            "observations": observed,
            "event_sources": list(targets),
            "events": produced,
            # 只有「有观测、且映射后的事件仍为 0」才算真的缺事件。
            "phantom_gap": observed > 0 and produced == 0,
            "mapped": targets != (source,),
        })
    return rows
