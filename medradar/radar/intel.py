"""The intelligence desk: event records rendered as reports, with the numbers read live from the store.

**Why this module exists.** `intelligence.py` (921 lines) already implements the editorial pipeline -
ARCHIVE / CANDIDATE / INTELLIGENCE, derived novelty including `FIRST_DISCOVERED_HISTORICAL`, and the
`_what_happened` / `_why_it_matters` / `_rd_attention` / `_uncertainty` fields. What it feeds is `/radar`, and that
page says of itself:

    「NEW」只说明这条记录是第一次出现在我们的台账里，不说明它是刚发生的新闻或监管决定

So the material and the editorial vocabulary both exist, and the **product** is still a change log next to a search
box. This module is the missing reader-facing layer: an event record plus a page that answers 「发生了什么、
影响谁、依据在哪、哪些还不知道」 for a reader who arrived without a query.

**Two rules this module enforces, both from the founder's editorial standard.**

1. **A transaction's status is part of the fact.** 「完成交割」「已签约未交割」「仅公告」 are three different things
   and the page prints them as three different things, each on its own row with its own source sentence. A record
   cannot say 「波士顿科学收购了霆升」 because the 10-Q says the deal is expected to close in Q4 2026 and has not.

2. **Numbers are not stored in the event file.** The record carries editorial content and identifiers (DUNS, group
   key); every count - devices, product codes, clearances - is read from `reference_slim.db` at render time. A
   hand-typed count in a JSON file drifts the first time the store is refreshed, which is the defect this repository
   has spent twenty rounds cataloguing.

**Backfill is labelled.** `novelty` is `FIRST_DISCOVERED_HISTORICAL` for the first record: the events happened in
August and September 2026 and MedRadar read them in December. The page says so in a banner rather than implying it
found them live.
"""

from __future__ import annotations

import html
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import quote
from typing import Any, Mapping, Sequence

from .paths import radar_paths
from .text_utils import esc, n  # noqa: F401 - re-export：外部按旧路径导入仍然可用

STATUS_LABEL = {
    "COMPLETED": ("已完成", "done"),
    "SIGNED_NOT_CLOSED": ("已签约 · 未交割", "pending"),
    "ANNOUNCED_ONLY": ("仅公告", "pending"),
    "MIXED": ("混合（见分行）", "mixed"),
}

NOVELTY_LABEL = {
    "NEW_EVENT": "新事件（源上标注在窗口内公开）",
    "UPDATED_EVENT": "既有记录在窗口内发生了变化",
    "FIRST_DISCOVERED_HISTORICAL": "历史补录——事件发生在更早，我们在这个日期才第一次读到",
}


def load_events(path: Path | None = None) -> tuple[list[dict[str, Any]], str]:
    """The event records, and the file's own generation stamp. Never raises for an absent file.

    **Two locations, in this order**, and the order matters:

    1. `<package>/radar/intel/events.json` - the committed record. It is editorial source, reviewed in a diff like
       code, so it lives in the package rather than under `data/`, which `.gitignore` excludes. The first version of
       this module read `data/radar/intel_events.json` and the commit silently skipped it: the page worked on the
       machine that had the file and would have 404'd everywhere else.
    2. `<radar root>/intel_events.json` - an operator override on the box, so a deploy can add a record without a
       code change. Absent in a clean checkout, which is why it is second.
    """
    candidates: list[Path] = []
    if path is not None:
        candidates.append(Path(path))
    else:
        candidates.append(Path(__file__).with_name("intel") / "events.json")
        try:
            candidates.append(radar_paths().root / "intel_events.json")
        except Exception:  # noqa: BLE001 - no configured root is one candidate fewer
            pass
    for candidate in candidates:
        try:
            payload = json.loads(candidate.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - try the next location
            continue
        events = [item for item in (payload.get("events") or []) if isinstance(item, Mapping)]
        return events, str(payload.get("generated_at") or "")
    return [], ""


def _store():
    from .reference import open_reference

    return open_reference()


def entity_readings(store: Any, entity: Mapping[str, Any]) -> dict[str, Any]:
    """Read one entity's register footprint: devices, product codes with their names, specialties.

    An acquirer has no single DUNS - Boston Scientific files through several legal entities - so a `group_key` is
    resolved through the same `groups.GROUPS` definition `/groups` uses. Reading only a DUNS would have printed
    「定位不到」 for the one company the report is about.

    Returns `available: False` with a reason rather than zeros when the identifier is absent - a company we cannot
    place is not a company with no devices.
    """
    out: dict[str, Any] = {"available": False, "reason": "", "devices": 0, "codes": [], "brands": [],
                           "scope": ""}
    duns = str(entity.get("duns") or "")
    group_key = str(entity.get("group_key") or "")

    if not duns and group_key:
        try:
            from . import groups as _groups

            group = next((g for g in _groups.GROUPS if g.key == group_key), None)
            if group is None:
                out["reason"] = f"集团定义里找不到 key={group_key}"
                return out
            members = _groups._entities(store, group)
            duns_list = [str(d) for member in members for d in (member.get("duns") or [])]
            out["scope"] = f"集团（{len(members)} 个法人合计）"
        except Exception as error:  # noqa: BLE001
            out["reason"] = f"集团读不出来：{type(error).__name__}"
            return out
        if not duns_list:
            out["available"] = True
            out["reason"] = "集团在这张注册表里没有法人"
            return out
    elif duns:
        duns_list = [duns]
    else:
        out["reason"] = "这条记录既没有 DUNS 也没有集团 key，无法在注册表里定位"
        return out

    try:
        marks = ",".join("?" * len(duns_list))
        rows = store.conn.execute(
            f"SELECT product_codes, brand_name FROM udi_device WHERE labeler_duns IN ({marks})",
            tuple(duns_list)).fetchall()
    except Exception as error:  # noqa: BLE001
        out["reason"] = f"注册表读不出来：{type(error).__name__}"
        return out
    if not rows:
        out["reason"] = f"注册表里没有这些法人的器械行（{len(duns_list)} 个 DUNS）"
        out["available"] = True
        return out
    counts: dict[str, int] = {}
    brands: list[str] = []
    for product_codes, brand in rows:
        try:
            codes = json.loads(product_codes) if product_codes else []
        except Exception:  # noqa: BLE001 - a bare string is still a code
            codes = [product_codes]
        for code in codes:
            text = str(code or "").strip()
            if text:
                counts[text] = counts.get(text, 0) + 1
        name = re.sub(r"\s+", " ", str(brand or "")).strip()
        if name and name not in brands:
            brands.append(name)
    codes_out = []
    for code, count in sorted(counts.items(), key=lambda pair: -pair[1]):
        row = None
        try:
            row = store.conn.execute(
                "SELECT device_name, medical_specialty, device_class FROM product_code_class"
                " WHERE product_code = ?", (code,)).fetchone()
        except Exception:  # noqa: BLE001
            row = None
        codes_out.append({
            "code": code,
            "count": count,
            "device_name": str((row or ["", "", ""])[0] or ""),
            "specialty": str((row or ["", "", ""])[1] or ""),
            "device_class": (row or ["", "", ""])[2],
        })
    out.update({"available": True, "devices": len(rows), "codes": codes_out, "brands": brands[:10]})
    return out


def _badge(status: str) -> str:
    label, tone = STATUS_LABEL.get(status, (status or "未知", "mixed"))
    return f'<span class="intel-status intel-{esc(tone)}">{esc(label)}</span>'


def _fact_row(fact: Mapping[str, Any]) -> str:
    detail = str(fact.get("detail") or "")
    return (
        '<li class="intel-fact">'
        f'<div class="intel-fact-head">{_badge(str(fact.get("status") or ""))}'
        f'<span>{esc(fact.get("statement"))}</span></div>'
        + (f'<p class="small">{esc(detail)}</p>' if detail else "")
        + f'<p class="small muted">出处：{esc(fact.get("source"))}</p>'
        '</li>'
    )


def _entity_block(entity: Mapping[str, Any], reading: Mapping[str, Any]) -> str:
    label = esc(entity.get("label"))
    role = esc(entity.get("role"))
    scope = str(reading.get("scope") or "")
    if not reading.get("available"):
        body = (f'<p class="small muted">注册表里定位不到：{esc(reading.get("reason"))}。'
                '这一栏留空，不填 0。</p>')
    elif not reading.get("devices"):
        body = f'<p class="small muted">{esc(reading.get("reason") or "注册表里没有器械行")}</p>'
    else:
        rows = "".join(
            f'<tr><td><a href="/code?code={esc(item["code"])}"><code>{esc(item["code"])}</code></a></td>'
            f'<td class="num">{n(item["count"])}</td>'
            f'<td>{esc(item["device_name"])}</td>'
            f'<td class="small muted">{esc(item["specialty"])}</td></tr>'
            for item in reading["codes"][:10])
        body = (f'<p class="small">{"（" + esc(scope) + "）" if scope else ""}'
                f'注册表里 <b>{n(reading["devices"])}</b> 台器械、'
                f'<b>{n(len(reading["codes"]))}</b> 个产品码：</p>'
                '<table class="grid"><thead><tr><th>产品码</th><th>器械数</th>'
                '<th>对应的器械类别</th><th>专科</th></tr></thead>'
                f'<tbody>{rows}</tbody></table>')
        brands = [b for b in reading.get("brands") or [] if b][:6]
        if brands:
            body += ('<p class="small muted">品牌名样本：'
                     + " · ".join(f'<code>{esc(b)}</code>' for b in brands) + '</p>')
    return (f'<div class="card intel-entity"><h3>{label}'
            f' <span class="small muted">{role}</span></h3>{body}</div>')


def _evidence_block(items: Sequence[Mapping[str, Any]]) -> str:
    if not items:
        return '<p class="small muted">这条记录没有登记一手来源。</p>'
    rows = []
    for item in items:
        url = str(item.get("url") or "")
        link = (f'<a href="{esc(url)}" rel="noopener">{esc(url)}</a>' if url else '<span class="muted">无链接</span>')
        rows.append(
            f'<li><b>{esc(item.get("kind"))}</b> · {esc(item.get("label"))}<br>{link}'
            + (f'<br><span class="small muted">{esc(item.get("access_note"))}</span>'
               if item.get("access_note") else "")
            + '</li>')
    return '<ul>' + "".join(rows) + '</ul>'


def _list_block(title: str, items: Sequence[Any], *, note: str = "") -> str:
    if not items:
        return ""
    body = "".join(f'<li>{esc(item)}</li>' for item in items)
    return (f'<section class="card"><h2>{esc(title)}</h2>'
            + (f'<p class="small muted">{esc(note)}</p>' if note else "")
            + f'<ul>{body}</ul></section>')


def _timeline_block(event: Mapping[str, Any]) -> str:
    """When each step happened, and which steps are still expectations.

    Founder requirement: 用户能够持续追踪一项重大企业事件. A reader following an acquisition needs the sequence, not a
    summary - and needs to see where 「done」 stops and 「expected」 starts. The two are rendered with different marks
    and the note says so, because a filing's `expected to close` is not a closing.
    """
    rows = event.get("timeline") or []
    if not rows:
        return ""
    items = []
    for row in rows:
        state = str(row.get("state") or "happened")
        status = str(row.get("status") or "")
        label, tone = STATUS_LABEL.get(status, ("", "mixed"))
        mark = "●" if state == "happened" else "○"
        cls = "intel-tl-done" if state == "happened" else "intel-tl-expected"
        note = str(row.get("note") or "")
        items.append(
            f'<li class="{cls}"><span class="intel-tl-mark">{mark}</span>'
            f'<span class="intel-tl-date">{esc(row.get("date"))}</span>'
            f'<span class="intel-tl-label">{esc(row.get("label"))}'
            + (f' <span class="intel-status intel-{esc(tone)}">{esc(label)}</span>' if label else "")
            + '</span>'
            + (f'<p class="small muted">{esc(note)}</p>' if note else "")
            + '</li>')
    note = event.get("timeline_note") or ""
    return ('<section class="card"><h2>事件时间线</h2>'
            + (f'<p class="small muted">{esc(note)}</p>' if note else "")
            + '<p class="small muted"><b>●</b> 已发生 · <b>○</b> 预计（尚未发生）</p>'
            + '<ol class="intel-timeline">' + "".join(items) + '</ol></section>')


def _analysis_block(items: Sequence[Mapping[str, Any]]) -> str:
    if not items:
        return ""
    rows = "".join(
        f'<li><p><b>{esc(item.get("claim"))}</b></p>'
        f'<p class="small">依据：{esc(item.get("basis"))}</p>'
        f'<p class="small muted">{esc(item.get("confidence"))}</p></li>'
        for item in items)
    return ('<section class="card"><h2>判断</h2>'
            '<p class="small muted">下面每一条都是判断，不是事实。依据写在同一段里，'
            '不能证实的地方写进「未知」。</p>'
            f'<ul>{rows}</ul></section>')


def event_page(event: Mapping[str, Any], *, store: Any = None, layout: Any = None, crumbs: Any = None,
               research_href: str = "") -> str:
    """One event as a report."""
    from . import pages as _pages

    layout = layout or _pages.layout
    crumbs = crumbs or _pages._crumbs
    event_id = str(event.get("id") or "")
    novelty = str(event.get("novelty") or "")
    banner = ""
    if novelty == "FIRST_DISCOVERED_HISTORICAL":
        banner = (f'<p class="intel-banner"><b>历史补录，不是实时发现。</b>'
                  f'{esc(event.get("novelty_note"))}</p>')

    readings: list[str] = []
    raw: list[dict[str, Any]] = []
    if store is not None:
        for entity in event.get("entities") or []:
            reading = entity_readings(store, entity)
            readings.append(_entity_block(entity, reading))
            if reading.get("devices"):
                raw.append({"label": str(entity.get("label")), "devices": reading["devices"],
                            "codes": reading["codes"]})
    else:
        readings.append('<p class="small muted">没有连上注册表，实体读数这一节没有数字可给。</p>')

    # The client-side half (founder directive: 不要全靠我们服务器渲染). The server keeps the SQL and the readable
    # rows; the browser takes the re-sorting, the filtering and the overlap, none of which needed a request before
    # because none of them existed. With JavaScript off this section degrades to its own <noscript> note and every
    # per-entity table above stays complete.
    from . import intel_client as _client

    client_section = ""
    client_script = ""
    if raw:
        client_section = (
            '<section class="card"><h2>全部产品码（浏览器内排序与筛选）</h2>'
            '<p class="small muted">上面三张表是服务端直出的，不改。这一张把三家的码并在一起，'
            '排序、按专科筛、按关键词筛都在你的浏览器里做，不会再向服务器要一次。'
            '数据已经嵌在这页里（gzip 后约 5.4 KB）。</p>'
            + _client.controls_markup()
            + '<table class="grid"><thead><tr><th>产品码</th><th>器械数</th>'
              '<th>器械类别</th><th>专科</th><th>公司</th></tr></thead>'
              '<tbody id="intel-codes-body"><tr><td colspan="5" class="muted small">'
              '（需要 JavaScript 才会填这张表；上面三张服务端表不受影响。）</td></tr></tbody></table>'
            '</section>'
            + _client.overlap_markup()
        )
        client_script = (
            '<script type="application/json" id="intel-codes">'
            + _client.codes_payload(raw).replace("</", "<\\/")
            + '</script>'
            + '<script>' + _client.SCRIPT + '</script>'
        )

    body = (
        crumbs([("首页", "/"), ("情报台", "/intel"), (str(event.get("headline"))[:20], "")])
        + f'<p class="small muted">事件研究'
        + f' · 类别 {esc(event.get("kind"))} · {esc(event.get("region"))}'
        + (f' · <a href="{esc(research_href)}">查看研究记录 →</a>' if research_href else '')
        + '</p>'
        + f'<h1>{esc(event.get("headline"))}</h1>'
        + banner
        + f'<p class="verdict">{esc(event.get("one_line"))}</p>'
        + f'<p class="small muted">首次读到：{esc(event.get("discovered_at"))}'
        + f' · 重要性 {esc((event.get("importance") or {}).get("band"))}'
        + f'（{(event.get("importance") or {}).get("score")}）'
        + f' · 补录说明：{esc(NOVELTY_LABEL.get(novelty, novelty))}</p>'
        + '<section class="card"><h2>发生了什么</h2>'
        + '<ul>' + "".join(_fact_row(f) for f in event.get("facts") or []) + '</ul>'
        + '<p class="small muted">每条都带状态。已完成与已签约不是一件事：'
        '签约之后仍可能不交割，所以本页不把签约写成收购完成。</p></section>'
        + '<section class="card"><h2>涉及的实体与它们在注册表里的技术面</h2>'
        + '<p class="small muted">下面的器械数、产品码都来自本地注册表，不是公司声明；'
        '点产品码可以看该码下的器械与厂商。</p>'
        + "".join(readings) + '</section>'
        + _timeline_block(event)
        + client_section
        + _analysis_block(event.get("analysis") or [])
        + _list_block("还不知道的", event.get("unknowns") or [],
                      note="这些是本页无法证实的地方。不填、不猜，列出来供后续监测。")
        + _list_block("接下来盯什么", event.get("monitor") or [],
                      note="每条都是一个可以核对的具体信号，不是形容。")
        + (f'<section class="card"><h2>中国视角</h2><p>{esc(event.get("china_angle"))}</p></section>'
           if event.get("china_angle") else "")
        + f'<section class="card"><h2>一手证据</h2>{_evidence_block(event.get("primary_evidence") or [])}</section>'
        + '<p class="small muted"><a href="/intel">← 情报台</a></p>'
        + client_script
    )
    return layout(title=f'{event.get("headline")} · 情报台 · MedRadar', body=body, active="intel")




def ledger_event(ledger_path: str | Path, event_id: str) -> dict[str, Any] | None:
    """Read one intel_event row (the discovery ledger, distinct from the curated events.json)."""
    try:
        connection = sqlite3.connect(f"file:{ledger_path}?mode=ro", uri=True, timeout=10)
        connection.row_factory = sqlite3.Row
    except sqlite3.Error:
        return None
    try:
        row = connection.execute(
            "SELECT event_id, event_type, title, summary, event_date, first_detected_at, source_id,"
            " importance, confidence, entities_json, evidence_json, extra_json"
            " FROM intel_event WHERE event_id = ?", (event_id,)).fetchone()
        return dict(row) if row is not None else None
    except sqlite3.Error:
        return None
    finally:
        connection.close()


def ledger_event_observation(ledger_path: str | Path, event: Mapping[str, Any]) -> dict[str, Any]:
    """Load the latest linked openFDA recall payload for one ledger event, or {} when unavailable.

    The intel_event.extra_json carries only a thin index of the original recall record. Quantitative and
    free-text fields (product_quantity, reason_for_recall, action, product_description, recall_status)
    live in observation_version.payload. Read-only, exact official identifier only; never guess a link.
    """
    if str(event.get("source_id") or "").strip().lower() != "openfda_recall":
        return {}
    try:
        extra = json.loads(event.get("extra_json") or "{}")
    except (TypeError, ValueError):
        extra = {}
    token = str((extra.get("recall_number") or extra.get("product_res_number") or "") if isinstance(extra, dict) else "").strip()
    if not token:
        return {}
    try:
        connection = sqlite3.connect(f"file:{ledger_path}?mode=ro", uri=True, timeout=10)
    except sqlite3.Error:
        return {}
    try:
        row = connection.execute(
            "SELECT v.payload FROM observation o JOIN observation_version v"
            " ON v.version_id = o.latest_version_id"
            " WHERE o.source = 'openfda_recall' AND (o.official_identifier = ? OR o.source_record_id = ?)"
            " ORDER BY o.rowid DESC LIMIT 1", (token, "recall:" + token)).fetchone()
        if row is None:
            return {}
        payload = json.loads(row[0])
        if not isinstance(payload, dict):
            return {}
        returned = str(payload.get("product_res_number") or "").strip()
        if returned and returned.upper() != token.upper():
            return {}
        return payload
    except (sqlite3.Error, TypeError, ValueError):
        return {}
    finally:
        connection.close()


def _ledger_json_list(text: Any) -> list[dict[str, Any]]:
    try:
        value = json.loads(text or "[]")
    except (TypeError, ValueError):
        return []
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


_INTEL_SOURCE_LABELS = {
    "hkex_news": "港交所披露易", "cninfo": "巨潮资讯", "sec_edgar": "SEC EDGAR", "nih_reporter": "NIH RePORTER",
    "openfda_510k": "FDA 510(k)", "openfda_pma": "FDA PMA", "openfda_udi": "FDA UDI", "openfda_maude": "FDA MAUDE",
    "openfda_recall": "FDA 召回", "clinicaltrials_gov": "ClinicalTrials.gov", "clinicaltrials": "ClinicalTrials.gov",
    "pubmed": "PubMed", "company_press": "公司公告",
}
_INTEL_ROLE_LABELS = {"subject": "主体", "target": "对象", "acquirer": "收购方", "seller": "出售方",
                      "grantee": "获资助方", "grantor": "资助方", "company": "公司", "product": "产品",
                      "regulator": "监管机构", "partner": "合作方"}
_INTEL_FIELD_LABELS = {"news_id": "新闻编号", "announcement_id": "公告编号", "stock_code": "股票代码",
                       "language": "语言", "file_type": "文件类型", "award_amount_usd": "奖励金额（美元）",
                       "agency": "机构", "document_id": "文件编号", "accession_number": "文件编号",
                       "form_type": "表格类型", "cik": "CIK", "ticker": "股票代码", "source_url": "原文链接",
                       # CUA-009: recall fields are domain facts, not anonymous supplemental fields.
                       "recall_number": "召回号", "product_res_number": "召回号", "res_event_number": "FDA事件号",
                       "recall_event_number": "FDA事件号", "cfres_id": "FDA记录ID（CFRES）",
                       "product_quantity": "涉及数量（FDA product_quantity）", "product": "受影响产品",
                       "product_description": "受影响产品、型号与版本", "root_cause": "原因分类",
                       "root_cause_description": "原因分类", "reason_for_recall": "风险机制（FDA原文）",
                       "action": "已通知措施（FDA原文）", "recall_status": "召回状态",
                       "distribution_pattern": "分发范围", "event_date_initiated": "启动日期",
                       "event_date_posted": "公告日期", "event_date_terminated": "终止日期",
                       "k_numbers": "关联510(k)", "product_code": "产品码", "window_days": "采集检索窗口（天）",
                       "state": "州/地区", "city": "城市", "openfda_device": "器械分类信息"}


def _intel_is_code(value: Any) -> bool:
    s = str(value or "").strip()
    return bool(s) and all(c.isascii() and (c.isalnum() or c in "_-") for c in s) and any(c.isalpha() for c in s)


def _intel_source_label(value: Any) -> str:
    s = str(value or "").strip()
    if not s:
        return "未标注来源"
    return _INTEL_SOURCE_LABELS.get(s.lower(), "公开来源" if _intel_is_code(s) else s)


def _intel_role_label(value: Any) -> str:
    s = str(value or "").strip()
    if not s:
        return "未标注角色"
    return _INTEL_ROLE_LABELS.get(s.lower(), "相关方" if _intel_is_code(s) else s)


def _intel_field_label(key: Any) -> str:
    s = str(key or "").strip()
    return _INTEL_FIELD_LABELS.get(s.lower(), "补充字段" if _intel_is_code(s) else s)


def _intel_value_text(key: Any, value: Any) -> str:
    k = str(key or "").strip().lower()
    if isinstance(value, bool):
        return "是" if value else "否"
    if k == "language":
        return {"zh": "中文", "zh-cn": "中文（简体）", "zh-hk": "中文（繁体）", "en": "英文"}.get(str(value).strip().lower(), str(value))
    if k == "file_type":
        return str(value).upper()
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _recall_payload_html(payload: Mapping[str, Any]) -> str:
    """Render official recall facts with Chinese labels while preserving English source wording."""
    if not isinstance(payload, Mapping) or not payload:
        return ""
    def value(key: str) -> Any:
        raw = payload.get(key)
        return "" if raw in (None, "", [], {}) else raw
    rows: list[tuple[str, str]] = []
    for label, key in (
        ("召回号", "product_res_number"), ("召回状态", "recall_status"), ("FDA事件号", "res_event_number"),
        ("FDA记录ID（CFRES）", "cfres_id"), ("召回企业", "recalling_firm"),
        ("启动日期", "event_date_initiated"), ("公告日期", "event_date_posted"),
        ("终止日期", "event_date_terminated"), ("原因分类", "root_cause_description"),
    ):
        raw = value(key)
        if raw != "":
            rows.append((label, esc(str(raw).strip())))
    quantity = value("product_quantity")
    if quantity != "":
        qtext = str(quantity).strip()
        if qtext.isdigit():
            qtext = f"{int(qtext):,}"
        rows.append(("涉及数量（FDA product_quantity）", esc(qtext)))
    for label, key in (("分发范围", "distribution_pattern"), ("产品码", "product_code")):
        raw = value(key)
        if raw != "":
            rows.append((label, esc(str(raw).strip())))
    k_numbers = value("k_numbers")
    if k_numbers != "":
        ktext = "、".join(str(x) for x in k_numbers) if isinstance(k_numbers, (list, tuple)) else str(k_numbers)
        if ktext.strip():
            rows.append(("关联510(k)", esc(ktext.strip())))
    def block(raw: Any, *, bullet: bool = False, semicolons: bool = False) -> str:
        text = str(raw or "").strip()
        if bullet:
            parts = [p.strip() for p in re.split(r"\s+-\s+(?=[A-Z])", text) if p.strip()]
            return "<br>• ".join(esc(p) for p in parts)
        if semicolons:
            parts = [p.strip() for p in text.split(";") if p.strip()]
            return ";<br>".join(esc(p) for p in parts)
        return "<br>".join(esc(p) for p in text.splitlines() if p.strip())
    long_blocks: list[tuple[str, str]] = []
    product_description = value("product_description") or value("product")
    if product_description != "":
        long_blocks.append(("受影响产品、型号与软件版本（FDA product_description 原文）", block(product_description, semicolons=True)))
    reason = value("reason_for_recall")
    if reason != "":
        long_blocks.append(("风险机制（FDA reason_for_recall 原文）", block(reason)))
    action = value("action")
    if action != "":
        long_blocks.append(("已通知的纠正措施（FDA action 原文）", block(action, bullet=True)))
    if not rows and not long_blocks:
        return ""
    parts = ['<section class="card"><h2>召回详情 · FDA 原文字段</h2>']
    if rows:
        parts.append('<ul class="small" style="line-height:1.65;margin:4px 0 8px 18px">'
                     + "".join(f"<li><b>{esc(label)}：</b>{text}</li>" for label, text in rows) + "</ul>")
    for label, html_text in long_blocks:
        parts.append(f'<h3 style="margin:10px 0 3px;font-size:15px">{esc(label)}</h3>')
        parts.append(f'<p class="small" style="margin:2px 0 8px;line-height:1.65">{html_text}</p>')
    if value("code_info") != "":
        parts.append('<p class="small muted">逐台型号/序列号/UDI 明细保留在原始 FDA 记录，本页不堆叠长列表；以上长段均为对应官方英文字段原文。</p>')
    parts.append("</section>")
    return "".join(parts)


def ledger_event_page(event: Mapping[str, Any], *, research_href: str = "", layout: Any = None,
                      observation: Mapping[str, Any] | None = None) -> str:
    """Minimal event page for an intel_event ledger row (research records link to these ids)."""
    from . import pages as _pages

    layout = layout or _pages.layout
    event_id = str(event.get("event_id") or "")
    title = str(event.get("title") or event_id)
    kind = str(event.get("event_type") or "")
    date = str(event.get("event_date") or event.get("first_detected_at") or "日期不明")
    source = str(event.get("source_id") or "不明")
    importance = event.get("importance")
    entities = _ledger_json_list(event.get("entities_json"))
    evidence = _ledger_json_list(event.get("evidence_json"))
    try:
        extra_obj = json.loads(event.get("extra_json") or "{}")
    except (TypeError, ValueError):
        extra_obj = {}
    kind_label = ""
    try:
        from .research_pages import EVENT_TYPE_LABELS
        kind_label = EVENT_TYPE_LABELS.get(kind, "")
    except Exception:  # noqa: BLE001 - the event page must render without the research UI
        kind_label = ""
    kind_text = kind_label or ("其他事件" if _intel_is_code(kind) else (kind or "未分类"))
    kind_href = f"/research?kind=event&type={quote(kind)}" if kind else ""
    facts = [f"日期：{date} · 类别：{kind_text} · 来源：{_intel_source_label(source)} · "
             f"重要度：{importance if importance is not None else '未记录'}"]
    if event.get("summary"):
        facts.append(str(event.get("summary"))[:400])
    entity_html = ""
    if entities:
        names = [str(item.get("name") or "").strip() for item in entities if str(item.get("name") or "").strip()]
        roles = [str(item.get("role") or "") for item in entities]
        entity_html = ('<section class="card"><h2>涉及实体</h2><ul>' + "".join(
            f'<li>{esc(name)}（{esc(_intel_role_label(role))}）</li>'
            for name, role in zip(names, roles)) + '</ul></section>')
    evidence_items = []
    for item in evidence[:8]:
        raw_url = str(item.get("url") or item.get("source_url") or "").strip()
        url = raw_url if raw_url.startswith(("http://", "https://")) else ""
        quote_text = str(item.get("quote") or item.get("source_type") or "")[:300]
        link = f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">查看原文 ↗</a>' if url else ""
        evidence_items.append(f'<li>{esc(quote_text)} {link}</li>')
    evidence_html = (('<section class="card"><h2>一手证据</h2><ul>' + "".join(evidence_items) + '</ul></section>')
                     if evidence_items else '')
    # CUA-009: the original recall payload carries quantity / mechanism / actions; show it as labelled
    # official prose instead of dumping anonymous extra_json pairs. Absent payload falls back to old fields.
    recall_html = _recall_payload_html(observation) if isinstance(observation, Mapping) else ""
    covered = ({"recall_number", "product_res_number", "product", "product_description", "root_cause",
                "root_cause_description", "event_date_initiated", "event_date_posted", "recall_event_number",
                "res_event_number", "cfres_id"} if recall_html else set())
    extra_fields = ""
    if isinstance(extra_obj, dict) and extra_obj:
        items = [(key, value) for key, value in extra_obj.items()
                 if value not in (None, "", [], {}) and str(key).lower() not in covered][:12]
        pairs = [f"{esc(_intel_field_label(key))}：{esc(_intel_value_text(key, value))}" for key, value in items]
        if pairs:
            heading = "采集字段" if recall_html else "关键字段"
            extra_fields = f'<section class="card"><h2>{heading}</h2><p class="small">' + " · ".join(pairs) + '</p></section>'
    body = (f'<p class="small muted" data-event-id="{esc(event_id)}">事件研究'
            + (f' · <a href="{esc(research_href)}">查看研究记录 →</a>' if research_href else '')
            + (f' · <a href="{esc(kind_href)}">同类事件研究 →</a>' if kind_href else '')
            + f' · 来源：{esc(_intel_source_label(source))}</p>'
            + f'<h1>{esc(title)}</h1>'
            + '<section class="card"><h2>事件台账</h2><ul>'
            + "".join(f'<li>{esc(fact)}</li>' for fact in facts)
            + '</ul></section>'
            + recall_html + entity_html + evidence_html + extra_fields
            + '<p class="small muted"><a href="/intel">← 情报台</a> · <a href="/research">研究记录</a></p>')
    return layout(title=f'{title} · 情报台 · MedRadar', body=body, active="intel")


def index_page(events: Sequence[Mapping[str, Any]], *, generated_at: str = "", layout: Any = None,
               crumbs: Any = None) -> str:
    """The desk: what we hold, how fresh it is, and what each record actually claims."""
    from . import pages as _pages

    layout = layout or _pages.layout
    crumbs = crumbs or _pages._crumbs

    if not events:
        listing = ('<section class="card"><h2>还没有情报记录</h2>'
                   '<p>情报台读的是 <code>data/radar/intel_events.json</code>。'
                   '这个文件现在没有可发布的记录——<b>所以这一页是空的，不是「今天没有新闻」</b>。'
                   '两者的区别很重要：一个是我们没写，一个是我们看了没发现。</p></section>')
    else:
        cards = []
        for event in events:
            counts = event.get("status_summary") or {}
            cards.append(
                '<article class="card intel-card">'
                f'<h2><a href="/intel/{esc(event.get("id"))}">{esc(event.get("headline"))}</a></h2>'
                f'<p>{esc(event.get("one_line"))}</p>'
                f'<p class="small muted">首次读到 {esc(event.get("discovered_at"))}'
                f' · 已完成 {n(counts.get("completed") or 0)}'
                f' · 已签约未交割 {n(counts.get("signed_not_closed") or 0)}'
                f' · 仅公告 {n(counts.get("announced_only") or 0)}</p>'
                '</article>')
        listing = "".join(cards)

    body = (
        crumbs([("首页", "/"), ("情报台", "")])
        + '<h1>情报台</h1>'
        + '<p class="verdict">这一页不需要你输入任何关键词。每条记录都回答四件事：'
        '发生了什么、影响谁、依据在哪、还有什么不知道。</p>'
        + '<p class="small muted">每条事实都能点到一手来源（先看 SEC 原文或监管文件）；'
        '每条判断都标注它是判断。数字来自本地注册表，渲染时读，不写死在文件里。</p>'
        + (f'<p class="small muted">记录文件生成于 {esc(generated_at)}。</p>' if generated_at else "")
        # Round 450. **A three-day-old report must say it is three days old.**
        #
        # Measured 2026-12-08: this page held one report, generated `2026-12-06T09:30:00Z`. It printed that timestamp
        # and nothing else - no age, no statement that the industry has moved since, and no pointer to where today's
        # events are. Founder rule 5 (历史补录必须明标，不许冒充实时发现) is exactly about this shape, and a reader who
        # lands here has no way to tell a live desk from an archive.
        + _age_note(generated_at)
        + f'<section>{listing}</section>'
    )
    return layout(title="情报台 · MedRadar", body=body, active="intel")


def _age_note(generated_at: str) -> str:
    """How old this desk's records are, and where the newest events actually are.

    Returns an empty string when the age cannot be computed - an unreadable timestamp is a gap, and inventing
    「几天前」 for it would be the same error as inventing a number.
    """
    stamp = str(generated_at or "").strip()
    if not stamp:
        return ""
    try:
        from datetime import datetime, timezone

        when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        # Round 450b. **Compare dates, not elapsed seconds.** `(now - when).days` on a 1.6-day gap returns 1, so a
        # record from 2026-12-06 printed as 「1 天前」 when read on 2026-12-08 - the reader counts two days because two
        # calendar days have passed. Truncation is the same class of error as the wrong-subject measurements.
        age = (datetime.now(timezone.utc).date() - when.date()).days
    except Exception:  # noqa: BLE001 - an unparseable stamp says nothing rather than something wrong
        return ""
    if age <= 0:
        return '<p class="small muted">这是今天的记录。每日动态在 <a href="/daily">每日情报</a>。</p>'
    return (f'<p class="small muted"><b>这不是今天写的</b>——最后一份记录是 '
            f'<b>{esc(when.date().isoformat())}</b>（{age} 天前）。'
            '这期间行业发生的事不在这页上，在 <a href="/daily">每日情报</a>；'
            '深度报道只在有值得写的事时才增补，不是每天一份。</p>')
