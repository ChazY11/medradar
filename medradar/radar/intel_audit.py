"""Internal intelligence audit centre (PHASE III, 2026-12-29).

One protected page answering, for every collector the radar knows: is it running, did its last run add anything,
and if not, why? The evidence is radar.db's own ledgers (source_state, sync_run, source_failure) - this module
observes them read-only and never triggers a collection.

Access: route /ops/intel-audit is guarded by MEDRADAR_AUDIT_TOKEN. When the variable is absent the route answers
404 (fail closed, hidden); with the variable set a request must present the token as Authorization: Bearer,
X-MedRadar-Audit-Token, or the password of HTTP Basic. No token is ever written into the page.
"""
from __future__ import annotations

import base64
import hmac
import html as _html
import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping

try:  # FastAPI is present wherever the web router is mounted; the pure state machine stays importable without it.
    from fastapi import Request as _Request
except Exception:  # pragma: no cover - only the stdlib-only core lacks FastAPI
    _Request = Any  # type: ignore[assignment,misc]

STATE_LABELS: dict[str, str] = {
    "healthy_new": "正常有新增",
    "healthy_idle": "正常无新增",
    "delayed": "源延迟",
    "network_error": "网络错误",
    "api_error": "API 异常",
    "db_error": "数据库错误",
    "parse_error": "解析失败",
    "stopped": "任务停止",
    "coverage_unknown": "覆盖未知",
    "needs_review": "待复核",
}
#: Problems first on the page, healthy last.
STATE_ORDER = ["db_error", "parse_error", "api_error", "network_error", "needs_review", "stopped",
               "coverage_unknown", "delayed", "healthy_new", "healthy_idle"]
_STATE_COLOR = {
    "healthy_new": "#166534", "healthy_idle": "#334155", "delayed": "#92400e",
    "network_error": "#b91c1c", "api_error": "#b91c1c", "db_error": "#7f1d1d", "parse_error": "#9a3412",
    "stopped": "#7f1d1d", "coverage_unknown": "#6b21a8", "needs_review": "#a16207",
}


def _e(v: Any) -> str:
    return _html.escape("" if v is None else str(v), quote=True)


def _db_path() -> Path:
    root = os.environ.get("MEDRADAR_RADAR_DIR", "") or str(Path(__file__).resolve().parents[2] / "data" / "radar")
    return Path(root) / "radar.db"


def _parse_dt(value: Any) -> datetime | None:
    s = str(value or "").strip()
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def _hours(value: Any, now: datetime) -> float | None:
    d = _parse_dt(value)
    return None if d is None else (now - d).total_seconds() / 3600.0


def _fmt(value: Any) -> str:
    d = _parse_dt(value)
    if d is None:
        return "—"
    return d.astimezone(timezone(timedelta(hours=8))).strftime("%m-%d %H:%M")


def classify_failure_text(text: str) -> str:
    """Map a failure message to one of the failure states. Unknown text -> needs_review, never healthy."""
    m = str(text or "").lower()
    if any(k in m for k in ("sqlite", "database is locked", "database table is locked", "disk i/o", "no such table",
                            "operationalerror", "db error", "postgres", "duplicate column", "readonly database")):
        return "db_error"
    if any(k in m for k in ("parsefailure", "parse failure", "parseerror", "parse error", "invalid json",
                            "jsondecodeerror", "decode error", "unmarshal", "xml parse", "解析")):
        return "parse_error"
    if any(k in m for k in ("ratelimited", "rate limit", "rate_limit", "429", "too many requests", "http 4", "http 5",
                            "bad request", "forbidden", "unauthorized", "status code", "api error", "refused:", "http_error",
                            # Round 32: real upstream texts from the radar's own ledgers. "TransientHttpError: 503 Service
                            # Unavailable" (europepmc) and "502 Bad Gateway" used to fall through to needs_review although
                            # they are textbook API/upstream failures; 24h outage simulations expect api_error.
                            "transienthttperror", "service unavailable", "bad gateway", "gateway timeout",
                            "internal server error", " 502", " 503", " 504")):
        return "api_error"
    if any(k in m for k in ("timeout", "timed out", "urlerror", "connection reset", "connection refused", "connectionerror",
                            "connection aborted", "name or service not known", "getaddrinfo", "dns", "ssl", "tls",
                            "network", "unreachable", "fetchfailed", "fetch_error", "remotedisconnected", "max retries")):
        return "network_error"
    return "needs_review"


def _errors_text(errors_json: Any) -> str:
    try:
        items = json.loads(errors_json or "[]")
    except Exception:
        return ""
    out = []
    if isinstance(items, list):
        for it in items[:3]:
            if isinstance(it, dict):
                out.append(" ".join(str(it.get(k) or "") for k in ("kind", "message", "error", "detail")))
            else:
                out.append(str(it))
    return " ".join(out)


def _counters(counters_json: Any) -> dict[str, Any]:
    try:
        d = json.loads(counters_json or "{}")
    except Exception:
        return {}
    return d if isinstance(d, dict) else {}


def classify_source(row: Mapping[str, Any], run: Mapping[str, Any] | None, new_obs: int, now: datetime) -> tuple[str, str]:
    """Return (state_code, reason). Pure function of the ledger row, the latest run and the observation window."""
    cadence = float(row["cadence_hours"] or 24)
    access = str(row["access_state"] or "").upper()
    enabled = row["enabled"]
    outcome = str(row["last_run_outcome"] or "").upper()
    status = str((run or {}).get("status") or "").upper()
    consec = int(row["consecutive_failures"] or 0)
    checked_age = _hours(row["last_checked_at"], now)
    success_age = _hours(row["last_success_check_at"], now)
    if enabled in (0, "0", False) or access in ("BLOCKED", "DISABLED", "PAUSED", "RETIRED"):
        return "stopped", f"access_state={access or '—'} enabled={enabled}；最近成功 {_fmt(row['last_success_check_at'])}；历史连续失败 {consec} 次"
    if checked_age is None and success_age is None and run is None:
        return "coverage_unknown", "source_state 没有检查/成功/运行记录，无法判断是否仍在采集"
    if consec > 0 or outcome in ("FAILED", "PARTIAL") or status in ("FAILED", "PARTIAL"):
        c = _counters((run or {}).get("counters_json"))
        state_msg = str(row["last_failure_message"] or "").strip()
        run_err = str(c.get("error") or "").strip()
        err_text = _errors_text((run or {}).get("errors_json"))
        blob = " ".join([state_msg, outcome, status, run_err, err_text])
        state = classify_failure_text(blob)
        msg = state_msg or f"outcome={outcome or '—'} status={status or '—'}"
        reason = f"{msg[:180]}（连续失败 {consec} 次；最近失败 {_fmt(row['last_failure_at'])}）"
        # The latest run's own errors can be more specific than source_state.last_failure_message. Production
        # 2026-12-29: OpenAlex's state message was a 429, while its latest sync_run carried RECORD_ERROR
        # "OperationalError: database or disk is full" from the disk-full night - the DB state is the news.
        hint = run_err or err_text
        if hint and classify_failure_text(hint) == state and classify_failure_text(msg) != state:
            reason = f"{msg[:110]}；最近运行错误：{hint[:130]}（连续失败 {consec} 次）"
        return state, reason
    if checked_age is not None and checked_age > max(3 * cadence, 24.0):
        return "stopped", f"最近一次检查在 {checked_age:.1f} 小时前，超过 3×节奏（{cadence:g}h）——没有调度或调度一直没跑"
    base_age = success_age if success_age is not None else checked_age
    if base_age is not None and base_age > cadence * 1.5:
        return "delayed", f"最近成功 {_fmt(row['last_success_check_at'])} 距今 {base_age:.1f} 小时，超过节奏 {cadence:g}h 的 1.5 倍（最近检查 {_fmt(row['last_checked_at'])}）"
    c = _counters((run or {}).get("counters_json"))
    rn = c.get("records_new")
    try:
        rn_int = int(rn) if rn is not None else None
    except (TypeError, ValueError):
        rn_int = None
    added = max(rn_int or 0, int(new_obs or 0))
    if added > 0:
        return "healthy_new", f"最近运行 {status or outcome or 'OK'}；records_new={rn_int if rn_int is not None else '—'}，近 24h 新观测 {int(new_obs or 0)}"
    return "healthy_idle", f"最近运行 {status or outcome or 'OK'}；本次无新增（records_new={rn_int if rn_int is not None else '—'}，近 24h 新观测 {int(new_obs or 0)}）"


def snapshot(db_path: str | Path | None = None, *, now: datetime | None = None) -> dict[str, Any]:
    """Read-only audit snapshot. A missing/unreadable DB is reported as an error, never as zero sources."""
    now = now or datetime.now(timezone.utc)
    path = Path(db_path) if db_path else _db_path()
    out: dict[str, Any] = {"generated_at": now.isoformat(), "db": str(path), "sources": [], "summary": {}, "total": 0, "error": ""}
    if not path.is_file():
        out["error"] = "radar.db 不存在或不可读——不能判断任何来源状态"
        return out
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        con.row_factory = sqlite3.Row
        try:
            rows = con.execute("SELECT source_id, label, cadence_hours, access_state, enabled, last_checked_at, last_success_check_at,"
                               " last_failure_at, last_failure_message, consecutive_failures, last_run_outcome FROM source_state").fetchall()
            last_run: dict[str, dict[str, Any]] = {}
            for r in con.execute("SELECT source, status, started_at, finished_at, counters_json, errors_json FROM sync_run ORDER BY started_at"):
                last_run[str(r["source"])] = dict(r)
            window_start = (now - timedelta(hours=24)).isoformat()
            new_obs: dict[str, int] = {}
            try:
                for r in con.execute("SELECT source, COUNT(*) AS n FROM observation WHERE first_observed_at >= ? GROUP BY source", (window_start,)):
                    new_obs[str(r["source"])] = int(r["n"] or 0)
            except sqlite3.Error:
                new_obs = {}
            fail24: dict[str, int] = {}
            try:
                for r in con.execute("SELECT source, COUNT(*) AS n FROM source_failure WHERE occurred_at >= ? GROUP BY source", (window_start,)):
                    fail24[str(r["source"])] = int(r["n"] or 0)
            except sqlite3.Error:
                fail24 = {}
        finally:
            con.close()
    except sqlite3.Error as error:
        out["error"] = f"radar.db 读取失败：{type(error).__name__}: {error}"
        return out
    sources = []
    for r in rows:
        sid = str(r["source_id"])
        run = last_run.get(sid)
        state, reason = classify_source(r, run, new_obs.get(sid, 0), now)
        c = _counters((run or {}).get("counters_json"))
        sources.append({"source_id": sid, "label": str(r["label"] or ""), "state": state, "state_label": STATE_LABELS[state],
                        "reason": reason, "cadence_hours": float(r["cadence_hours"] or 24), "access_state": str(r["access_state"] or ""),
                        "enabled": bool(r["enabled"]), "last_checked_at": str(r["last_checked_at"] or ""),
                        "last_success_at": str(r["last_success_check_at"] or ""), "consecutive_failures": int(r["consecutive_failures"] or 0),
                        "last_run_status": str((run or {}).get("status") or r["last_run_outcome"] or ""),
                        "records_new": c.get("records_new"), "new_obs_24h": new_obs.get(sid, 0), "failures_24h": fail24.get(sid, 0)})
    order = {s: i for i, s in enumerate(STATE_ORDER)}
    sources.sort(key=lambda x: (order.get(x["state"], 99), -x["failures_24h"], x["source_id"]))
    summary = {s: sum(1 for x in sources if x["state"] == s) for s in STATE_ORDER}
    out.update({"sources": sources, "summary": summary, "total": len(sources)})
    return out


def _h(headers: Any, name: str) -> str:
    try:
        for k, v in headers.items():
            if str(k).lower() == name.lower():
                return str(v or "")
    except Exception:
        pass
    return ""


def authorized(headers: Any, expected: str) -> bool:
    """True only when the request carries the configured token. An empty expected token never authorises."""
    expected = str(expected or "").strip()
    if not expected:
        return False
    token = _h(headers, "x-medradar-audit-token").strip()
    auth = _h(headers, "authorization").strip()
    low = auth.lower()
    if not token and low.startswith("bearer "):
        token = auth[7:].strip()
    if not token and low.startswith("basic "):
        try:
            raw = base64.b64decode(auth[6:].strip()).decode("utf-8", "replace")
            if ":" in raw:
                token = raw.split(":", 1)[1]
        except Exception:
            token = ""
    return bool(token) and hmac.compare_digest(token, expected)


_CSS = (
    "body{margin:0;background:#f4f7fb;color:#0b1220;font:14px/1.55 Inter,-apple-system,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif}"
    ".wrap{max-width:1440px;margin:0 auto;padding:22px 22px 40px}"
    ".kicker{font-size:12px;letter-spacing:.12em;color:#2b7fc4;font-weight:700}"
    "h1{font-size:28px;margin:6px 0 6px}.sub{color:#475569;margin:0 0 14px;max-width:1100px}"
    ".chips{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.chip{border:1px solid #d7e0ec;background:#fff;border-radius:999px;padding:4px 12px;font-size:13px}"
    ".chip b{margin-left:4px}table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #dce4ee;border-radius:10px;overflow:hidden}"
    "th,td{padding:8px 9px;border-bottom:1px solid #e8eef5;vertical-align:top;text-align:left;font-size:13px}"
    "th{background:#f1f5f9;color:#334155;font-weight:600;white-space:nowrap}td.num{text-align:right;white-space:nowrap}"
    ".badge{display:inline-block;color:#fff;border-radius:6px;padding:2px 8px;font-size:12px;font-weight:700;white-space:nowrap}"
    ".sid{font-family:ui-monospace,Consolas,monospace;font-size:12px;color:#334155}.muted{color:#64748b}.reason{max-width:460px;overflow-wrap:anywhere}"
    ".note{background:#fff;border:1px solid #dce4ee;border-radius:10px;padding:12px 14px;margin:14px 0}.note li{margin:3px 0}"
    ".warn{background:#fef2f2;border-color:#fecaca;color:#7f1d1d}"
)


def render(snap: Mapping[str, Any]) -> str:
    from .pages import layout
    total = int(snap.get("total") or 0)
    gen = _fmt(snap.get("generated_at"))
    chips = "".join(f'<span class="chip">{_e(STATE_LABELS[s])}<b>{int((snap.get("summary") or {}).get(s) or 0)}</b></span>' for s in STATE_ORDER)
    body_parts = []
    if snap.get("error"):
        body_parts.append(f'<div class="note warn"><b>读不出审计数据。</b>{_e(snap.get("error"))}——这表示无法判断，不等于各来源正常。</div>')
    elif not total:
        body_parts.append('<div class="note warn"><b>source_state 为空。</b>没有任何来源台账，无法判断采集状态。</div>')
    if total:
        rows_html = []
        for s in snap.get("sources") or []:
            color = _STATE_COLOR.get(str(s["state"]), "#334155")
            rn = s.get("records_new")
            rn_txt = "—" if rn is None else str(rn)
            rows_html.append(
                "<tr>"
                f'<td><div>{_e(s["label"] or s["source_id"])}</div><div class="sid">{_e(s["source_id"])}</div></td>'
                f'<td><span class="badge" style="background:{color}">{_e(s["state_label"])}</span></td>'
                f'<td class="muted">{_e(_fmt(s["last_checked_at"]))}<br><span class="sid">{s["cadence_hours"]:g}h 节奏</span></td>'
                f'<td class="muted">{_e(_fmt(s["last_success_at"]))}</td>'
                f'<td class="num">{int(s["consecutive_failures"])}</td>'
                f'<td class="num">{_e(s["last_run_status"] or "—")}</td>'
                f'<td class="num">{_e(rn_txt)} / {int(s["new_obs_24h"])}</td>'
                f'<td class="num">{int(s["failures_24h"])}</td>'
                f'<td class="reason">{_e(s["reason"])}</td>'
                "</tr>")
        body_parts.append('<table><thead><tr><th>来源</th><th>状态</th><th>最近检查 / 节奏</th><th>最近成功</th><th>连续失败</th><th>最近运行</th><th>records_new / 近24h新观测</th><th>24h失败</th><th>原因与证据</th></tr></thead><tbody>' + "".join(rows_html) + "</tbody></table>")
    legend = "".join(f'<li><b>{_e(STATE_LABELS[s])}</b>：{_e(desc)}</li>' for s, desc in (
        ("healthy_new", "启用中，最近一次成功检查在 1.5×节奏内，且本次 records_new>0 或近 24h 有新观测。" ),
        ("healthy_idle", "启用中，最近一次成功检查在 1.5×节奏内，本次无新增——源正常但没有新发布。"),
        ("delayed", "启用中且有检查，但最近一次成功已超过 1.5×节奏（未达任务停止阈值）。"),
        ("network_error", "最近运行失败且错误文本是超时/连接/DNS/TLS/网络类。"),
        ("api_error", "最近运行失败且错误文本是 HTTP 4xx/5xx、429 限流、403 拒绝等。"),
        ("db_error", "最近运行失败且错误文本是 sqlite/数据库锁/磁盘 I/O/缺表等。"),
        ("parse_error", "最近运行失败且错误文本是 JSON/XML/解析类。"),
        ("stopped", "access_state=BLOCKED/DISABLED/PAUSED 或 enabled=0，或最近一次检查已超过 3×节奏或 24h 没再跑。"),
        ("coverage_unknown", "source_state 有记录但没有任何检查/成功/运行时间，无法判断。"),
        ("needs_review", "连续失败或最近运行 FAILED/PARTIAL，但错误文本不属于上面任何一类——需要人工看原始错误。"),
    ))
    body = ('<div class="wrap" style="font-family:inherit"><div class="kicker">INTERNAL · MEDRADAR INTELLIGENCE AUDIT</div>'
            '<h1>内部情报审计中心</h1>'
            f'<p class="sub">逐源采集状态机。只读 radar.db 的 source_state / sync_run / source_failure / observation 台账，不触发采集。生成时间 {_e(gen)}（北京时间）· {total} 个来源 · 内部页面，不对外索引。</p>'
            f'<div class="chips">{chips}</div>' + "".join(body_parts) +
            '<div class="note"><b>状态机判定顺序</b>：停用/阻断 → 覆盖未知 → 失败证据（按错误文本分 数据库/解析/API/网络，否则待复核）→ 超过 3×节奏没检查=任务停止 → 成功超过 1.5×节奏=源延迟 → 正常有新增 / 正常无新增。<br><span class="muted">注：source_state.observations_total 全为 0，不用于判定；新增看 sync_run.counters_json.records_new 与 observation 近 24h 首次数。</span></div>'
            f'<ul class="note" style="padding-left:30px">{legend}</ul></div>')
    return layout(title="内部情报审计中心 · MedRadar", body=f'<style>{_CSS}</style>' + body, active="ops")


def register(router: Any) -> None:
    from fastapi.responses import HTMLResponse

    @router.get("/ops/intel-audit", response_class=HTMLResponse)
    def intel_audit_view(request: _Request) -> Any:
        expected = (os.environ.get("MEDRADAR_AUDIT_TOKEN") or "").strip()
        headers = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer"}
        if not expected:
            return HTMLResponse('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>404</title><body><h1>404</h1></body></html>', status_code=404, headers=headers)
        if not authorized(request.headers, expected):
            return HTMLResponse('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>需要内部审计令牌</title><body><h1>401 · 需要内部审计令牌</h1><p>请通过 Authorization: Bearer 或 HTTP Basic 提供内部审计令牌。</p></body></html>', status_code=401, headers={**headers, "WWW-Authenticate": 'Basic realm="MedRadar Internal Audit"'})
        return HTMLResponse(render(snapshot()), headers=headers)
