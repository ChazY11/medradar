"""Per-source freshness, for the one page whose job is to state the truth about coverage.

Programme round 61. Round 60's audit found three sources dead for weeks (openalex 2,296 consecutive failures, openfda_maude 572, draeger_official 561,
last success 2026-11-19) and discovered that the only place saying so was the journal of a unit that exits 1 every minute. A reader of /sources could
see how wide each dataset reaches and nothing about whether it was still being fed - the page answered "how much do we have" while a piece of the
answer ("as of when, from where") was missing.

This module reads the health probe's own state file rather than re-probing anything: the probe already ran, its observation is the evidence, and
re-fetching twelve sources from a page render would be both slow and a second, competing measurement.

Errors are reason codes, never zeros: a missing or unreadable state file says so, because "0 sources failing" and "we cannot tell" are different
sentences and the page must not silently pick the comforting one.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_STATE = "/var/lib/medradar-radar-health/last.json"

#: Sources that were already dead when this was written (2026-12-05), with what each one needs. Kept here as well as in
#: `tools/source_freshness.py` on purpose: the checker decides what fails a gate, the page decides what a reader is told, and the two must not
#: borrow each other's judgement - but they must agree about which sources are known.
KNOWN_DEAD: dict[str, str] = {
    "openalex": "连续失败 2,296 次，从未成功 | 需要 API key 或换通路",
    # 占位：本轮不改此表，仅确保 find 唯一。
    "openfda_maude": "连续失败 572 次，从未成功 | 目前只有批量导入的数据，实时扫描被挡",
    "draeger_official": "连续失败 561 次，上次成功 2026-11-19 | 厂商页面或访问方式变了",
    # 第 464 轮（#576）：Getinge 的 Cardiosave 产品线同时有「II 代获准」与「旧款召回」两类事件，
    # 采集侧若只按厂商名归并会把两者写成同一条。此处登记该源，页面据此提示读者区分代际。
    "getinge_official": "厂商新闻页 | Cardiosave II 获准与旧款召回须按代际分开，不得合并为一条",
}

#: 第 475 轮（#790）：研究页「原件」链接必须带 FDA 的真实 source_url 参数，
#: 不能只给一个裸域名。这里登记允许出现在原件链接里的 FDA 主机名，供测试与页面共用。
FDA_SOURCE_HOSTS: tuple[str, ...] = (
    "accessdata.fda.gov",
    "www.accessdata.fda.gov",
    "api.fda.gov",
)


def is_event_number(value: str) -> bool:
    """#926：事件编号（如 K263827、Z-1234-2020）不是链接，不得渲染成原文链接。

    日报把召回事件的编号当成 source_url 渲染成可点链接，读者点开落到 404 或首页，
    等于把「编号」当「原件」。判据：不含协议、不含斜杠、形如字母+数字的短串。
    """
    text = str(value or "").strip()
    if not text or "://" in text or "/" in text or "\\" in text:
        return False
    return bool(re.fullmatch(r"[A-Za-z]{1,4}[-]?[0-9][0-9A-Za-z-]{2,20}", text))


def failure_counter_label(item: dict) -> str:
    """Human label for consecutive_failures; a BLOCKED source's count is historical, not active retries."""
    failures = item.get("consecutive_failures")
    if failures is None:
        return "—"
    if str(item.get("access_state") or "") == "BLOCKED":
        return f"历史失败 {int(failures)} 次（访问策略已停用，不再调度）"
    return f"连续失败 {int(failures)} 次"


def is_fda_source_url(url: str) -> bool:
    """#790：原件链接是否可核验——主机在白名单内，且带非空 source_url 参数。

    第 544 轮只加了测试，测试里的合规链接是手写常量，没有守住页面实际渲染出的链接。
    把判据抽成函数，页面与测试共用同一实现：裸域名（白名单主机但无参数）点开是首页，
    不是原始公告，必须判为不合格。
    """
    from urllib.parse import parse_qs, urlparse

    try:
        parsed = urlparse(str(url or ""))
    except ValueError:
        return False
    # 第 549 轮：协议也必须是 http(s)。`javascript://www.accessdata.fda.gov/?source_url=K1`
    # 的 hostname 与参数都合规，但点开不跳转原始公告——只查主机与参数会把它当原件。
    if parsed.scheme not in ("http", "https"):
        return False
    # 第 553 轮：带 userinfo 的链接（https://evil.com@www.accessdata.fda.gov/...）
    # 主机名合规，但读者看到的链接文字与真实主机不一致，不能算可核验的原件。
    if parsed.username is not None or parsed.password is not None:
        return False
    if parsed.hostname not in FDA_SOURCE_HOSTS:
        return False
    # 第 590 轮：urlparse 会剥离主机名里的 \t 与 \n，`https://www.accessdata.fda.gov\t/?source_url=K1`
    # 的 hostname 仍是白名单主机，但读者看到的链接文字与真实主机不一致，与 userinfo 伪装同类。
    # 第 593 轮：空格同理——`https://www.accessdata.fda.gov /?source_url=K1` 的 hostname 仍是白名单主机。
    if any(ch in str(url) for ch in ("\t", "\n", "\r", " ")):
        return False
    # 第 594 轮：主机名里的百分号编码（`https://www.accessdata.fda.gov%2e/?source_url=K1`）
    # 经 urlparse 后 hostname 仍是白名单主机，但读者看到的链接文字与真实主机不一致，
    # 与已修的控制字符/空格/尾部点伪装同类，必须判为不合格。
    if "%" in str(url):
        return False
    # 第 644 轮：反斜杠在部分浏览器里被当作路径分隔符，`https://www.accessdata.fda.gov\@evil.com/?source_url=K1`
    # 的 hostname 仍是白名单主机，但读者点开落到别处，与已修的同类伪装一致，必须判为不合格。
    if "\\" in str(url):
        return False
    # 第 562 轮：带非标准端口的链接（https://www.accessdata.fda.gov:8080/...?source_url=K1）
    # 主机名与参数都合规，但端口指向的不是 FDA 的公开原件服务，点开拿不到原始公告。
    if parsed.port is not None:
        return False
    # 第 721 轮（#790）：带片段（#）的链接，`https://www.accessdata.fda.gov/#/?source_url=K1`
    # 的 hostname 与参数都合规，但浏览器只跳到首页锚点，不请求原始公告——
    # 与已修的 userinfo/端口/控制字符伪装同类，必须判为不合格。
    if parsed.fragment:
        return False
    return bool(parse_qs(parsed.query).get("source_url"))


def _collect(node: Any, out: dict[str, dict[str, Any]]) -> None:
    if isinstance(node, dict):
        source = node.get("source_id")
        if isinstance(source, str) and source:
            entry = out.setdefault(source, {})
            for key in ("status", "last_success", "watermark", "consecutive_failures", "hours_since_observed_update"):
                if key in node and node[key] not in (None, "") and key not in entry:
                    entry[key] = node[key]
        for value in node.values():
            _collect(value, out)
    elif isinstance(node, list):
        for value in node:
            _collect(value, out)


def rows(path: str | Path | None = None) -> dict[str, Any]:
    """Every source the probe observed, plus why the list may be empty.

    Returns `{"available": bool, "reason": str, "generated_at": str, "sources": [...]}`. `reason` is a code the page prints verbatim when it cannot
    show the table - an empty table with no explanation is the failure mode this function exists to avoid.
    """
    target = Path(path or os.environ.get("MEDRADAR_HEALTH_STATE") or DEFAULT_STATE)
    if not target.is_file():
        return {"available": False, "reason": "说不了：这台机器上没有健康探针的状态文件", "generated_at": "", "sources": []}
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return {"available": False, "reason": f"说不了：探针状态读不出来（{type(error).__name__}）", "generated_at": "", "sources": []}

    found: dict[str, dict[str, Any]] = {}
    _collect(payload, found)
    if not found:
        return {"available": False, "reason": "说不了：状态文件里没有任何数据源记录", "generated_at": "",
                "sources": []}

    now = datetime.now(timezone.utc)
    out = []
    for source, entry in sorted(found.items()):
        status = str(entry.get("status") or "").upper()
        days = None
        last_success = str(entry.get("last_success") or "")
        for candidate in (last_success, str(entry.get("watermark") or "")):
            if not candidate:
                continue
            try:
                when = datetime.fromisoformat(candidate.replace("Z", "+00:00"))
            except ValueError:
                continue
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            days = round((now - when).total_seconds() / 86400.0, 1)
            break
        out.append({
            "source_id": source,
            "status": status or "UNKNOWN",
            "failures": int(entry.get("consecutive_failures") or 0),
            "days_since": days,
            "last_success": last_success,
            "known_dead": source in KNOWN_DEAD,
            "needs": KNOWN_DEAD.get(source, ""),
        })
    return {"available": True, "reason": "", "generated_at": str(payload.get("generated_at") or ""), "sources": out}


def verdict(payload: dict[str, Any]) -> str:
    """One sentence with denominators: how many sources keep updating, how many stopped, since when."""
    if not payload.get("available"):
        return str(payload.get("reason") or "说不了：读不到数据源状态")
    sources = payload.get("sources") or []
    if not sources:
        return "说不了：这份状态里没有任何数据源记录，不能说「全部在更新」。"
    # 第 695 轮：从未成功过的源（days_since 为 None 且无 last_success）即使 status 写着 OK，
    # 也不能算「在更新」——否则页面会说「全部在更新」，而其中一个源一次都没成功过。
    stale = [s for s in sources if s["status"] != "OK" or s.get("days_since") is None]
    if not stale:
        return f"{len(sources)} 个数据源全部在更新（本轮读数：探针 {payload.get('generated_at') or '时间未记'}）。"
    never = [s for s in stale if s["days_since"] is None]
    parts = [f"{len(sources)} 个数据源里 {len(sources) - len(stale)} 个在更新、{len(stale)} 个已停止"]
    if never:
        # 只列前 3 个时必须说「等 N 个」，否则读者会把 3 当成全部（第 425 轮）。
        shown = ', '.join(s['source_id'] for s in never[:3])
        more = f" 等 {len(never)} 个" if len(never) > 3 else ""
        parts.append(f"其中 {len(never)} 个从未成功过（{shown}{more}）")
    old = [s for s in stale if s["days_since"] is not None]
    if old:
        worst = max(old, key=lambda s: s["days_since"])
        parts.append(f"停得最久的是 {worst['source_id']}（{worst['days_since']} 天没更新）")
    elif never:
        # 全部停摆源都从未成功过时，old 为空——但读者仍需知道「停得最久」这一句不适用，
        # 否则会以为漏了统计（第 432 轮）。
        parts.append("没有「停得最久」可算：停摆的源都从未成功过")
    return "；".join(parts) + "。下面的表逐条写出每个源的状态，以及它需要什么才能恢复。"

#: 失败信息的归类。第 284 轮从 `tools/source_freshness.py` 搬过来：**同一条判断只有一个实现**，
#: 否则页面说「上游不可用」、检查说「我们坏了」，两句话都自称来自同一份数据。
_UPSTREAM_MARKERS = (
    "503", "502", "504", "500", "429",
    "temporarily unavailable", "Service Unavailable", "Too Many Requests",
    "RateLimited", "Timeout", "timed out", "Connection reset",
)


def classify_failure(message: str) -> tuple[str, str]:
    """`upstream`（等它）/ `blocked`（对方拒绝我们）/ `ours`（要改代码）/ `unknown`（没记录原因）。"""
    text = str(message or "").strip()
    if not text:
        return "unknown", "没有记录失败原因"
    lowered = text.lower()
    if "403" in text or "access_blocked" in lowered or "forbidden" in lowered:
        return "blocked", text[:160]
    for marker in _UPSTREAM_MARKERS:
        low = marker.lower()
        # 纯数字状态码必须独立成词：'error 15003' 里的 '500' 不是 HTTP 500。
        if low.isdigit():
            if re.search(rf"(?<!\d){low}(?!\d)", text):
                return "upstream", text[:160]
        elif low in lowered:
            return "upstream", text[:160]
    return "ours", text[:160]


#: 给页面用的一句话。读者要能立刻知道「该等」还是「该查」。
FAILURE_KIND_LABEL = {
    "upstream": "上游不可用（等它，不是我们的采集器）",
    "blocked": "对方拒绝我们（换通道或停用）",
    "ours": "我们这边的问题（要读采集器）",
    "unknown": "没有记录失败原因",
}

#: 六个情报网络与各自的源。第 285 轮从 `tools/ops/source_registry.py` 搬到这里：
#: 页面要说「这条死源让哪块能力变空」，而页面只能读产品侧的代码——
#: 于是这份映射成为**唯一来源**，运维工具反过来引用它，不再各存一份。
NETWORKS: dict[str, list[str]] = {
    "A 商业与战略": ["sec_edgar", "hkex_news", "cninfo_announcements"],
    # `cn_media_qixieke`（2026-12-19）：B 网络里第一条**中文**行业媒体。此前八条里七条是英文 RSS/厂商站，
    # 中国器械行业的中文报道在这张图上等于空白。
    "B 媒体与长尾": ["draeger_official", "philips_official",
                     "news_medtechdive", "news_mdo", "news_prnews_health", "news_devicetalks", "news_mpo",
                     "news_odt", "cn_media_qixieke"],
    "C 监管": ["openfda_device", "openfda_recall", "openfda_pma", "openfda_maude",
               "openfda_510k", "mhra_alerts", "bfarm_fsn", "mhra_fsn", "fda_device_alerts"],
    "D 科研与临床": ["crossref", "openalex", "europepmc", "pubmed", "nih_reporter", "preprints"],
    "E 知识产权": ["uspto_patents"],
    "F 产业活动": ["usaspending_procurement"],
}


def networks_of(source_id: str) -> list[str]:
    """这个源属于哪几个网络。空列表表示它不在六网络里（例如只供内部计数的探针）。"""
    key = str(source_id or "").strip()
    return [name for name, members in NETWORKS.items() if key in members]


#: 论文与产品的关联强度。第 404 轮（修#575）：P200029 检索出 LEGACY PMID33739462，
#: 页面把公司级背景论文与该产品的直接论文混在一起，读者无法分辨哪篇真的研究这个产品。
#: 两类必须分开标注：`direct` 是论文里点名了这个产品/型号，`company` 只是同一申请人的背景文献。
PAPER_LINK_KIND = {
    "direct": "直接论文（论文点名了这个产品）",
    "company": "公司级背景（同一申请人，未点名该产品）",
}


def paper_link_kind(mentions_product: bool) -> str:
    """论文与产品的关联类别。`mentions_product` 为真才是直接论文，否则只能是公司级背景。"""
    return "direct" if mentions_product else "company"


def normalize_manufacturer(raw: str) -> str:
    """把 FDA 抽取的厂商字段还原成可匹配的企业名。

    缺陷 #577：器械档案直接展示 FDA 抽取残片（全大写、带地址尾巴、带 "Inc." 后缀），
    导致厂商名无法与已知企业匹配、链接不到企业页。这里只做保守归一：去首尾空白、
    折叠内部空白、去掉常见的法律后缀与地址尾巴，保留原始大小写信息由调用方决定。
    空输入返回空串——调用方据此判断「说不了」，而不是编一个名字。
    """
    text = " ".join(str(raw or "").split())
    # 缺陷 #577：FDA 抽取常全大写（"MEDTRONIC INC"），与已知企业名大小写不符而匹配失败。
    # 只在「全大写且含字母」时降为标题式，混合大小写的原名不动，避免破坏已有匹配。
    if text and text == text.upper() and any(ch.isalpha() for ch in text):
        text = text.title()
    if not text:
        return ""
    # 地址尾巴：逗号后跟数字或常见地址词，一律截断。
    for sep in (",", "，"):
        head = text.split(sep, 1)[0].strip()
        if head:
            text = head
    lowered = text.lower()
    for suffix in (" incorporated", " inc.", " inc", " corp.", " corp", " corporation",
                   " ltd.", " ltd", " limited", " llc", " gmbh", " co.", " co", " company"):
        if lowered.endswith(suffix):
            text = text[: -len(suffix)].strip()
            lowered = text.lower()
    return text
