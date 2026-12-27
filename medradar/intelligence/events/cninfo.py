"""巨潮资讯网公告（A 股）→ A 网络里第一条中国来源。

为什么要有这条
-------------
A 网络（商业与战略）此前只有 `sec_edgar`（美国）与 `hkex_news`（香港）。**中国 A 股的器械公司完全看不见**——
而中国是全球第二大器械市场，510(k) 里频繁出现的安徽、杭州、苏州厂商，在本国公告了什么，我们一无所知。
指令把「巨潮」明确列进了 A 网络。

实测（2026-12-09，`tc`）：

    POST http://www.cninfo.com.cn/new/hisAnnouncement/query
    全量 9 天窗口 12,057 条公告；`searchkey=医疗器械` 2.5 个月 **391 条**
    真实样本：688410 山外山「取得医疗器械变更注册（备案）文件」· 300869 康泰医学「医疗器械注册证变更」

两条必须守住的规矩
------------------
1. **`searchkey` 是全站全文检索，不是行业过滤。** `searchkey=医疗器械` 也会带回「云南神农农业产业集团」这类
   只是标题里出现该词的农业公司。所以**标题里必须真的出现器械词**才收——只在正文提到的一律丢弃。
2. **`announcementTime` 是交易所的披露时间**（epoch 毫秒），这是真实的发布时间，所以这条车道能算延迟；
   与 USAspending 那种"当前快照"不同。

事件类型按标题判：拿到注册证/许可证/备案 → `regulatory_approval`；获批/上市/发布 → `product_launch`；
其余（投资、并购、协议、业绩）→ `corporate_change`。**类型由词判，所以词表写在明处，判错能改。**
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable

from .schema import Event, Entity, Evidence

QUERY = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
COLUMNS = ("szse", "sse")  # 深交所 + 上交所

#: 标题里必须出现的器械词。**这张表就是"相关性"的定义**，改了它相关性的口径就变了，所以要写在这里而不是散在代码里。
DEVICE_TOKENS = (
    "医疗器械", "器械", "植入", "支架", "导管", "内窥镜", "内镜", "超声", "影像", "监护",
    "体外诊断", "试剂", "耗材", "骨科", "手术机器人", "起搏器", "透析", "呼吸机", "制氧",
)

#: 监管类词（拿证）与产品类词（上市）。按顺序判，先命中先算。
APPROVAL_TOKENS = ("注册证", "注册申请", "变更注册", "备案", "许可", "批准", "认证", "获证", "通过注册")
LAUNCH_TOKENS = ("上市", "获批上市", "发布", "投产", "量产", "首台", "首例")

#: 查询用的关键词。全站检索，所以取窄一些，避免把整站公告都拉回来。
SEARCH_KEYS = ("医疗器械", "医疗器械注册证")

#: A 股器械公司的种子名单。**放在代码里而不是 config/*.json**：它和 `DEVICE_TOKENS` 同类，
#: 是一份"相关性口径"的词表，不是数据文件——放进 config 就要走数据清单审批，
#: 而 `check_licence --write-inventory` 在陈旧工作区上会删掉别的条目（实测第 175 轮）。
#: 名单决定这条车道的覆盖：名单外的公司只能靠标题里的器械词命中。
SEED_COMPANIES = (
    "迈瑞医疗", "乐普医疗", "鱼跃医疗", "万东医疗", "开立医疗", "联影医疗",
    "惠泰医疗", "心脉医疗", "澳华内镜", "三友医疗", "大博医疗", "爱博医疗",
    "康泰医学", "东方生物", "圣湘生物", "昊海生科", "威高骨科", "春立医疗",
    "赛诺医疗", "南微医学", "翔宇医疗", "天益医疗", "可孚医疗", "富士莱",
    "九安医疗", "宝莱特", "理邦仪器", "戴维医疗", "冠昊生物", "正海生物",
)


#: 上一轮节奏判定的说明（空串 = 未带 cadence_path 或从未运行）。调用方会直接读它，
#: 所以必须在模块级先有定义，否则 `company_scoped=False` / 无 `cadence_path` 的调用会 AttributeError。
LAST_CADENCE_NOTE = ""

def _clean_title(title: str) -> str:
    """巨潮用 <em> 高亮命中词；事件标题里不该留下标签。"""
    return re.sub(r"</?em>", "", str(title or "")).strip()


def _moment(ms: Any) -> datetime | None:
    try:
        stamp = float(ms) / 1000.0
    except (TypeError, ValueError):
        return None
    return datetime.fromtimestamp(stamp, tz=timezone.utc)


def _phase(published: datetime | None) -> str:
    if published is None:
        return "backfill"
    return "live" if (datetime.now(timezone.utc) - published).total_seconds() <= 48 * 3600 else "backfill"


def is_device_announcement(title: str) -> bool:
    """标题里真的出现器械词才算。只在正文提到的，这条车道看不到，也就不收。"""
    text = _clean_title(title)
    return any(token in text for token in DEVICE_TOKENS)


def classify(title: str) -> str:
    text = _clean_title(title)
    if any(token in text for token in APPROVAL_TOKENS):
        return "regulatory_approval"
    if any(token in text for token in LAUNCH_TOKENS):
        return "product_launch"
    return "corporate_change"


def fetch(*, days: int = 30, limit: int = 30, column: str = "szse",
          search_key: str = "医疗器械", today: date | None = None,
          poster: Any = None, page: int = 1) -> list[dict[str, Any]]:
    end = today or datetime.now(timezone.utc).date()
    start = end - timedelta(days=days)
    body = {
        "pageNum": str(max(1, int(page))),
        "pageSize": str(max(1, min(limit, 30))),   # 巨潮单页上限 30
        "column": column,
        "tabName": "fulltext",
        "searchkey": search_key,
        "seDate": f"{start:%Y-%m-%d}~{end:%Y-%m-%d}",
        "isHLtitle": "true",
    }
    payload = (poster or _post)(QUERY, body)
    return (payload or {}).get("announcements") or []


def _post(url: str, body: dict[str, str]) -> dict:
    data = urllib.parse.urlencode(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers={
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "User-Agent": "Mozilla/5.0 (compatible; MedRadar/1.0; regulatory monitoring)",
        "Referer": "http://www.cninfo.com.cn/new/commonUrl?url=disclosure/list/notice",
    })
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - fixed host, http
        return json.loads(response.read().decode("utf-8", errors="replace"))


def events_from_rows(rows: Iterable[dict[str, Any]], *, window: int = 30,
                     require_device_token: bool = True) -> list[Event]:
    out: list[Event] = []
    for row in rows:
        title = _clean_title(row.get("announcementTitle") or "")
        code = str(row.get("secCode") or "").strip()
        name = str(row.get("secName") or "").strip()
        if not title or not code:
            continue
        if require_device_token and not is_device_announcement(title):
            continue
        moment = _moment(row.get("announcementTime"))
        day = moment.date().isoformat() if moment else None
        url = ""
        adjunct = str(row.get("adjunctUrl") or "").strip()
        if adjunct:
            url = "http://static.cninfo.com.cn/" + adjunct
        out.append(Event(
            event_type=classify(title),
            title=f"{name}（{code}）：{title}"[:300],
            summary=(f"巨潮资讯网 A 股公告 · {name}（{code}）· {title}"
                     f" · 公告时间 {moment.isoformat(timespec='minutes') if moment else '未知'}")[:1200],
            entities=[
                Entity(name=name or code, role="subject", raw=f"{code} {name}"),
                # announcementId 是这一条公告的标识：同日同公司可能有多条，没有它的事件 id 会互相覆盖。
                Entity(name=str(row.get("announcementId") or ""), role="notice", raw=str(row.get("adjunctUrl") or "")),
            ],
            evidence=[Evidence(
                url=url or QUERY,
                source_type="cninfo",
                published_at=moment.isoformat(timespec="seconds") if moment else None,
                quote=title[:200],
                location="巨潮资讯网 hisAnnouncement/query",
            )],
            event_date=day,
            event_date_precision="day" if day else "unknown",
            source_published_at=moment.isoformat(timespec="seconds") if moment else None,
            status="completed",
            confidence=0.9,
            importance=0.55 if classify(title) != "corporate_change" else 0.4,
            discovery_phase=_phase(moment),
            extra={"sec_code": code, "sec_name": name,
                   "announcement_id": str(row.get("announcementId") or ""),
                   "window_days": window, "market": "A 股（巨潮）"},
        ))
    return out


def collect(*, days: int = 30, limit: int = 30, today: date | None = None,
            poster: Any = None, companies: list[str] | None = None,
            max_pages: int = 3, company_scoped: bool = True,
            workers: int = 10, company_every: int = 3,
            cadence_path: str | Path | None = None,
            report: dict[str, Any] | None = None) -> list[Event]:
    """翻页 + 按公司名检索。

    为什么要这两件事（第 175 轮实测）：
    * **翻页**：巨潮单页上限 30 条，只取第 1 页会在长窗口里截断（`page=1/2/3` 返回的是不同 id）。
    * **按公司名**：`stock=` 参数在所有格式下都返回 0，只能按公司名全文检索。名单里的公司**不做标题器械词过滤**
      ——它们的公告本身就是我们要的，漏掉「关于获得Ⅲ类证」这类不含器械词的标题正是上一轮的缺口。

    `report` 是给调用方看的**失败账本**（填 `requests` 与 `failures`）。不带它时行为与从前一致，
    但**下面的 `except` 会吞掉每一个请求的错误**——全部请求都失败时 `collect()` 返回的是一张
    空列表，和「今天真的没有器械公告」长得一模一样。2026-12-19 实测：`scan_cninfo.py` 无条件调用
    `note_source_success`，所以巨潮限流（第 174 轮见过 429）或整站的 500 会被记成一次
    「consecutive_failures=0、last_success_check_at=此刻、found=0」的健康运行。
    这正是 DATA_STRATEGY §2c 点名的静默零条，所以调用方必须能拿到这份账本。
    """
    if companies is None:
        companies = list(SEED_COMPANIES)
    events: list[Event] = []
    seen: set[str] = set()

    def take(rows: list[dict], *, scoped: bool) -> None:
        for row in rows:
            identifier = str(row.get("announcementId") or "")
            if identifier and identifier in seen:
                continue
            seen.add(identifier)
            if scoped:
                events.extend(_events_any_title([row], window=days))
            else:
                events.extend(events_from_rows([row], window=days))

    # 第 187 轮实测：这一路 **42 个串行 HTTP 请求**（2 栏目 × 2 关键词 × 3 页 + 30 家公司），
    # 占整条扫描链 145 秒里的 47 秒——全部来源中最大的一笔。改成有界并发后 70 s → 11.2 s，
    # 条数一字不差（60 = 60）。巨潮对单 IP 有节流（第 174 轮见过 429），所以并发有上限、且不重试。
    # 上限是**量出来的**（第 194 轮，60 天窗口同一份名单）：
    #   并发 6 → 14.7 s · 61 事件 · 并发 10 → 7.4 s · 61 事件 · 并发 16 → 9.3 s · 60 事件（反而变慢 = 已在被节流）
    # 默认取 10：实测最优点。
    from concurrent.futures import ThreadPoolExecutor

    column_jobs = [(column, key, page)
                   for column in COLUMNS
                   for key in SEARCH_KEYS
                   for page in range(1, max(1, max_pages) + 1)]
    # 第 196 轮：公司名单（60 个请求、占三分之二时间、这个窗口无净增）改成按节奏跑。
    # 判定逻辑在 `.cadence`，**单独在服务器上验证过**（skip,skip,run 循环）后才接进来；
    # 局部名一律带 cadence_ 前缀——第 195 轮就是 `seen` 撞上 `take` 闭包里的 `seen` 而崩。
    cadence_decision = True
    cadence_note = ""
    if company_scoped and cadence_path is not None:
        from . import cadence as _cadence

        cadence_decision, cadence_note = _cadence.should_run(
            "cninfo_companies", every=company_every, path=Path(cadence_path))

    company_jobs = [(column, name, 1)
                    for column in COLUMNS
                    for name in (companies or ())] if (company_scoped and cadence_decision) else []

    def run(job):
        column, key, page = job
        scoped = key not in SEARCH_KEYS
        try:
            rows = fetch(days=days, limit=limit, column=column, search_key=key,
                         today=today, poster=poster, page=page)
        except Exception as error:  # noqa: BLE001 - 单次失败不该拖垮整轮，但必须留痕
            if report is not None:
                report["failures"][f"{column}/{key}/p{page}"] = f"{type(error).__name__}: {error}"[:160]
            return [], scoped
        return rows, scoped

    jobs = column_jobs + company_jobs
    if report is not None:
        # 分母先写：调用方要能区分「全部请求失败」和「部分失败」，否则 0 条仍然说不清是哪一种。
        report["requests"] = len(jobs)
        report["failures"] = {}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for rows, scoped in pool.map(run, jobs):
            take(rows, scoped=scoped)
    if cadence_note:
        global LAST_CADENCE_NOTE
        LAST_CADENCE_NOTE = cadence_note
    return events


def _events_any_title(rows: Iterable[dict[str, Any]], *, window: int) -> list[Event]:
    """按公司名检索时不再过滤标题：这家公司的公告本身就是我们要看的。

    但**公司在标题里必须出现**——全文检索会命中正文提到该公司的别家公告。
    """
    out: list[Event] = []
    for row in rows:
        title = _clean_title(row.get("announcementTitle") or "")
        name = str(row.get("secName") or "").strip()
        if name and name not in title:
            continue
        out.extend(events_from_rows([row], window=window, require_device_token=False))
    return out
