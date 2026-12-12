"""研究记录的页面：`/research` 与 `/research/<subject>`（R8）。

**为什么单独一个模块。** `pages.py` 是 12,090 行、265 个函数的单文件，任何一次插入都要先证明锚点唯一且
位置正确（`AGENTS.md` 的两条失败形状都发生在这个文件里）。研究记录是两个新页面，不修改任何既有页面，
所以它写在独立模块里，只在 `pages.py` 注册两条路由——**新函数不碰旧函数，读路径也不碰写路径**。

**读的是什么。** `radar.db` 的 `research_report`（R7 落库）。页面只读，`open_read_only()` 保证连写都打不开。

**为什么页面上要写缺口数。** 一份研究记录的诚实程度等于它敢写多少「不知道」。列表页把
`facts / gaps / evidence` 三个数并排给出，就是为了让读者一眼看出哪份记录只是身份信息、哪份真的读到了东西。
"""

from __future__ import annotations

import html
import json
import sqlite3
from pathlib import Path
from typing import Any

# The three states are defined once, in `research.py`. Re-typing the literals here would make this module a second
# place that decides what "we could not measure this" is called - and the gap audit correctly flags a bare string
# that looks like a reason code but is not in the catalogue.
from .research import ABSENT, PRESENT, UNKNOWN


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _connect(ledger_path: str | Path) -> sqlite3.Connection | None:
    path = Path(ledger_path)
    if not path.is_file():
        return None
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection
    except sqlite3.Error:
        return None


def _has_table(connection: sqlite3.Connection) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='research_report'").fetchone() is not None


STATUS_LABEL = {PRESENT: "有证据", ABSENT: "查过没有", UNKNOWN: "查不了"}
STATUS_CLASS = {PRESENT: "ok", ABSENT: "gap", UNKNOWN: "gap"}


def reports(ledger_path: str | Path, *, limit: int = 50) -> list[dict[str, Any]]:
    """Latest report per subject, newest first. One row per subject, not per run."""
    connection = _connect(ledger_path)
    if connection is None:
        return []
    try:
        if not _has_table(connection):
            return []
        rows = connection.execute(
            "SELECT subject, title, facts_count, gaps_count, evidence_count, generated_at, report_id"
            " FROM research_report r WHERE generated_at = ("
            "   SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject)"
            " ORDER BY generated_at DESC LIMIT ?", (int(limit),)).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def report(ledger_path: str | Path, subject: str) -> dict[str, Any] | None:
    connection = _connect(ledger_path)
    if connection is None:
        return None
    try:
        if not _has_table(connection):
            return None
        row = connection.execute(
            "SELECT * FROM research_report WHERE subject = ? ORDER BY generated_at DESC LIMIT 1",
            (subject,)).fetchone()
        if row is None:
            return None
        payload = dict(row)
        try:
            payload["sections"] = json.loads(payload.get("sections") or "[]")
        except (TypeError, ValueError):
            payload["sections"] = []
        return payload
    finally:
        connection.close()


def index_body(ledger_path: str | Path, *, limit: int = 50) -> str:
    """Keep the latest-per-subject query here; the directory's filtering works on those real rows."""
    rows = reports(ledger_path, limit=limit)
    from .research_experience import render_index

    return render_index(rows)


def detail_body(ledger_path: str | Path, subject: str) -> str | None:
    """Read the stored payload here; keep its progressive presentation in a separate, reviewable component.

    The reader accepts both the legacy table/key evidence and newer source_url / quotation / specification fields.
    A missing subject still returns None so the existing route keeps its 404 contract.
    """
    payload = report(ledger_path, subject)
    if payload is None:
        return None
    from .research_experience import render_report

    return render_report(payload, subject=subject)
