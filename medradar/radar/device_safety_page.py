"""Route-boundary installation of model-level safety evidence on ``/device``.

The large pages module stays untouched. The package installs this wrapper beside the
existing PMA/lineage/company guards, so parallel page work cannot be overwritten and the
core package keeps the same optional-web dependency boundary.
"""
from __future__ import annotations

from functools import wraps
import html
import json
from typing import Any, Mapping, Sequence
from urllib.parse import quote

esc = html.escape

from .device_safety import (
    ACCESSORY_OR_CONSUMABLE,
    CATEGORY_BACKGROUND,
    DIRECT_MODEL,
    FIRM_OTHER_PRODUCT,
    PLATFORM_OTHER_MODEL,
    RELATION_LABELS,
    UNCONFIRMED,
    classify_maude,
    classify_recall,
)


def _safety_event_evidence_in_ledger(
    brand: str, company: str = "", product_codes: Sequence[str] = (), *,
    models: Sequence[str] = (), di: str = "", submissions: Sequence[str] = (),
) -> list[dict[str, str]]:
    """Read the existing event/observation ledger and attribute each source record.

    One FDA recall event may contain several product records. Every recall/MDR observation is
    therefore classified and returned separately; an event id never merges their model, lot,
    PMA/K number or official URL. Missing ledgers remain a page-local empty result.
    """
    import os
    import sqlite3

    if not any((brand, company, product_codes, models, di, submissions)):
        return []
    root = str(os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    path = os.path.join(root, "radar.db")
    subject = {
        "brand": brand, "company": company, "product_codes": tuple(product_codes or ()),
        "models": tuple(models or ()), "di": di, "submissions": tuple(submissions or ()),
    }
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=15)
        try:
            columns = {str(row[1]) for row in connection.execute("PRAGMA table_info(intel_event)")}
            required = {"title", "extra_json", "first_detected_at", "event_type"}
            if not required <= columns:
                return []
            selected = ["title", "extra_json", "first_detected_at"]
            for name in ("event_id", "source_id", "event_date", "source_published_at", "evidence_json"):
                selected.append(name if name in columns else f"NULL AS {name}")
            rows = connection.execute(
                f"SELECT {', '.join(selected)} FROM intel_event WHERE event_type = 'safety_event'"
            ).fetchall()
            events = [dict(zip(
                ("title", "extra_json", "first_detected_at", "event_id", "source_id",
                 "event_date", "source_published_at", "evidence_json"), row,
            )) for row in rows]

            wanted: set[str] = set()
            for event in events:
                try:
                    extra = json.loads(event["extra_json"] or "{}")
                except ValueError:
                    extra = {}
                event["extra"] = extra if isinstance(extra, dict) else {}
                keys: list[tuple[str, str]] = []
                mdr = str(event["extra"].get("mdr_report_key") or "").strip()
                if mdr:
                    keys.append(("maude", mdr))
                recall_numbers = _string_values(event["extra"].get("recall_numbers"))
                primary_recall = str(event["extra"].get("recall_number") or "").strip()
                if primary_recall:
                    recall_numbers = (primary_recall,) + tuple(
                        value for value in recall_numbers if value != primary_recall)
                for number in dict.fromkeys(recall_numbers):
                    keys.append(("recall", number))
                event["keys"] = keys
                wanted.update((("mdr" if kind == "maude" else kind) + ":" + number)
                              for kind, number in keys if number)

            payload_by_key: dict[str, dict[str, Any]] = {}
            if wanted:
                placeholders = ",".join("?" for _ in wanted)
                id_by_record: dict[str, str] = {}
                for record, observation_id in connection.execute(
                        f"SELECT source_record_id, observation_id FROM observation"
                        f" WHERE source_record_id IN ({placeholders})", tuple(wanted)):
                    id_by_record[str(record)] = str(observation_id)
                ids = list(set(id_by_record.values()))
                if ids:
                    ip = ",".join("?" for _ in ids)
                    for observation_id, payload in connection.execute(
                            f"SELECT observation_id, payload FROM observation_version"
                            f" WHERE observation_id IN ({ip})", tuple(ids)):
                        try:
                            parsed = json.loads(payload or "{}")
                        except ValueError:
                            continue
                        if isinstance(parsed, dict):
                            for record, mapped_id in id_by_record.items():
                                if mapped_id == str(observation_id):
                                    payload_by_key[record] = parsed

            records: dict[tuple[str, str, str], dict[str, str]] = {}
            for event in events:
                title = " ".join(str(event["title"] or "").split())
                keys = event["keys"]
                if not keys:
                    source_id = str(event.get("source_id") or "")
                    if source_id == "openfda_recall" or "召回" in title or "recall" in title.lower():
                        keys = [("recall", "")]
                    else:
                        keys = [("maude", "")]
                for kind, number in keys:
                    source_key = ("mdr" if kind == "maude" else kind) + ":" + number
                    payload = payload_by_key.get(source_key, {}) if number else {}
                    if kind == "recall":
                        relation, basis = classify_recall(payload, subject, event_title=title)
                    else:
                        relation, basis = classify_maude(payload, subject, event_title=title)
                    if not relation:
                        continue
                    extra = event["extra"]
                    recall_number = str(payload.get("product_res_number") or number or "").strip()
                    cfres = str(payload.get("cfres_id") or extra.get("cfres_id") or "").strip()
                    event_number = str(
                        payload.get("res_event_number") or extra.get("recall_event_number") or "").strip()
                    description = str(payload.get("product_description") or "").strip()
                    if kind == "recall" and description:
                        firm = str(payload.get("recalling_firm") or "").strip()
                        if not firm:
                            firm = title.split(" 召回 ", 1)[0] if " 召回 " in title else ""
                        full_title = (firm + " 召回 " if firm else "") + description
                        if recall_number:
                            full_title += "（" + recall_number + "）"
                    else:
                        full_title = title
                    if kind == "recall" and cfres:
                        official_url = ("https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfres/"
                                        "res.cfm?id=" + quote(cfres))
                    elif kind == "recall" and recall_number:
                        official_url = ("https://api.fda.gov/device/recall.json?search="
                                        "product_res_number:" + quote(recall_number))
                    elif number:
                        official_url = ("https://api.fda.gov/device/event.json?search=mdr_report_key:"
                                        + quote(number))
                    else:
                        official_url = ""
                    detected = str(event.get("first_detected_at") or "")
                    record = {
                        "event_id": str(event.get("event_id") or ""),
                        "source_type": kind,
                        "title": full_title,
                        "relation": relation,
                        "basis": basis,
                        "official_url": official_url,
                        "recall_number": recall_number,
                        "recall_event_number": event_number,
                        "cfres_id": cfres,
                        "code_info": str(payload.get("code_info") or ""),
                        "reason": str(payload.get("reason_for_recall") or payload.get(
                            "root_cause_description") or extra.get("root_cause") or ""),
                        "initiated": str(payload.get("event_date_initiated") or extra.get(
                            "event_date_initiated") or event.get("event_date") or ""),
                        "published": str(payload.get("event_date_posted") or extra.get(
                            "event_date_posted") or event.get("source_published_at") or ""),
                        "detected": detected,
                        "mdr_report_key": number if kind == "maude" else "",
                    }
                    dedup = (kind, recall_number or number,
                             cfres or str(event.get("event_id") or "") or full_title)
                    previous = records.get(dedup)
                    if previous is None or (detected and detected < previous["detected"]):
                        records[dedup] = record
            return sorted(records.values(), key=lambda item: (item["detected"], item["title"]), reverse=True)
        finally:
            connection.close()
    except Exception:  # noqa: BLE001 - a missing ledger is not a reason to fail the page
        return []


def _string_values(value: Any) -> tuple[str, ...]:
    if isinstance(value, str):
        return (value.strip(),) if value.strip() else ()
    if isinstance(value, Sequence):
        return tuple(str(item).strip() for item in value if str(item).strip())
    return ()


def _safety_events_in_ledger(brand: str, company: str = "",
                              product_codes: Sequence[str] = ()) -> tuple[int, list[str]]:
    """Compatibility projection for older callers: count and the first three full titles."""
    records = _safety_event_evidence_in_ledger(brand, company, product_codes)
    return len(records), [record["title"] for record in records[:3]]


def _safety_relation_label(record: Mapping[str, Any]) -> str:
    relation = str(record.get("relation") or "")
    if relation == DIRECT_MODEL and "未进一步限定型号" in str(record.get("basis") or ""):
        return "直接关联当前批文（未细分型号）"
    return RELATION_LABELS.get(relation, UNCONFIRMED)


def _render_safety_evidence(records: Sequence[Mapping[str, Any]]) -> str:
    """Render each record with its attribution and source, not just a count/title fragment."""
    from .pages import safe_href

    if not records:
        return ""

    def one(record: Mapping[str, Any]) -> str:
        title = esc(str(record.get("title") or "（无标题）"))
        url = safe_href(record.get("official_url"))
        heading = f'<a href="{url}" rel="noopener noreferrer" target="_blank">{title}</a>' if url else title
        meta = ["匹配依据：" + str(record.get("basis") or "未说明")]
        if record.get("recall_number"):
            meta.append("召回编号 " + str(record["recall_number"]))
        if record.get("cfres_id"):
            meta.append("FDA Recall Record ID " + str(record["cfres_id"]))
        if record.get("recall_event_number"):
            meta.append("Recall Event ID " + str(record["recall_event_number"]) + "（聚合身份）")
        if record.get("mdr_report_key"):
            meta.append("MAUDE 报告键 " + str(record["mdr_report_key"]))
        lines = [
            '<span class="small"><b>' + esc(_safety_relation_label(record)) + '</b> · '
            + esc(" · ".join(meta)) + '</span>'
        ]
        if record.get("code_info"):
            code_info = str(record["code_info"])
            if len(code_info) > 1600:
                code_info = code_info[:1600] + "……（完整批次见 FDA 原件）"
            lines.append("受影响信息：" + esc(code_info))
        if record.get("reason"):
            reason = str(record["reason"])
            lines.append("原因：" + esc(reason[:800] + ("……" if len(reason) > 800 else "")))
        clocks = []
        if record.get("initiated"):
            clocks.append("厂商发起 " + esc(str(record["initiated"])[:10]))
        if record.get("published"):
            clocks.append("FDA 发布 " + esc(str(record["published"])[:10]))
        if record.get("detected"):
            clocks.append("本站发现 " + esc(str(record["detected"])[:16].replace("T", " ")))
        if clocks:
            lines.append('<span class="muted">' + " · ".join(clocks) + '</span>')
        return ('<li style="margin:0 0 12px">' + heading + '<br>'
                + '<br>'.join('<span class="small">' + line + '</span>' for line in lines) + '</li>')

    direct = [record for record in records if record.get("relation") == DIRECT_MODEL]
    related = [record for record in records if record.get("relation") != DIRECT_MODEL]
    out = []
    if direct:
        out.append('<details open><summary class="small">直接匹配记录 '
                   + str(len(direct)) + ' 条（逐条打开原始证据）</summary><ul class="small" '
                   + 'style="margin:8px 0 4px 18px">' + "".join(one(record) for record in direct)
                   + '</ul></details>')
    if related:
        out.append('<details><summary class="small">相关背景 '
                   + str(len(related)) + ' 条（不是当前型号的直接召回）</summary>'
                   + '<p class="small muted">以下记录按平台、配件、类别、厂商或未确认关系分级；'
                   + '不得解读为当前型号被召回。</p><ul class="small" style="margin:8px 0 4px 18px">'
                   + "".join(one(record) for record in related) + '</ul></details>')
    if any(record.get("source_type") == "maude" for record in records):
        out.append('<p class="small muted">MAUDE 是个案不良事件报送，不证明因果关系，'
                   + '也不能据此计算真实故障率。</p>')
    return "".join(out)




def install(pages: Any) -> Any:
    """Wrap only the safety question; the rest of the device page stays original."""
    original = pages._device_one_liner
    if getattr(original, "_model_safety_accuracy_installed", False):
        return original

    @wraps(original)
    def device_one_liner(head: Any, timeline: Any = None, **kwargs: Any) -> str:
        rendered = original(head, timeline, **kwargs)
        failures = kwargs.get("failures")
        failures_count = int(getattr(failures, "events", 0) or 0)
        failures_note = "品牌族匹配" if getattr(failures, "method", "") == "brand_exact" else ""
        safety = (f"<b>{failures_count:,}</b> 条失效记录"
                  + (f"（{esc(failures_note)}）" if failures_note else "")
                  if failures_count else
                  "没有匹配到失效记录（按型号与品牌查过；索引没匹配到不等于没有不良事件）")
        try:
            summary_map = dict(getattr(timeline, "clearances", None) or {})
        except Exception:  # noqa: BLE001
            summary_map = {}
        models = tuple(dict.fromkeys(value for value in (
            str(getattr(head, "version_or_model", "") or "").strip(),
            str(getattr(head, "catalog_number", "") or "").strip(),
        ) if value))
        records = _safety_event_evidence_in_ledger(
            str(getattr(head, "brand_name", "") or ""),
            str(getattr(head, "company_name", "") or ""),
            tuple(getattr(head, "product_codes", None) or ()), models=models,
            di=str(getattr(head, "di", "") or ""), submissions=tuple(summary_map))
        if records:
            direct = [record for record in records if record["relation"] == DIRECT_MODEL]
            recalls = [record for record in direct if record["source_type"] == "recall"]
            safety += f"；<b>{len(direct):,} 条</b>直接安全记录"
            if recalls:
                safety += f"（其中 FDA 召回 {len(recalls):,} 条）"
            safety += _render_safety_evidence(records)
        start_marker = '<li><b>有安全信号吗？</b>'
        end_marker = '<li><b>有研究吗？</b>'
        start = rendered.find(start_marker)
        end = rendered.find(end_marker, start)
        if start < 0 or end < 0:
            return rendered
        replacement = f'{start_marker} {safety}。</li>'
        return rendered[:start] + replacement + rendered[end:]

    device_one_liner._model_safety_accuracy_installed = True
    pages._device_one_liner = device_one_liner
    # Public for regression tests and other callers that need record-level evidence.
    pages._safety_event_evidence_in_ledger = _safety_event_evidence_in_ledger
    return device_one_liner
