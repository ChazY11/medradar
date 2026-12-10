#!/usr/bin/env python3
"""把 `intel_event.entities_json` 的 subject 补进已有的 `daily/<date>.json` 的 `entity_name`。

Round 621b. 为什么要有这个脚本：

代码改了，但 `daily/2026-12-10.json` 是**旧采集**写的，`entity_name` 是空的。所以 `/daily` 今天仍然
不显示那条 `歸創橋通` 的关联档案，直到明天 07:00 新采集跑过。用户今天看不到修复。

重跑整个 `daily_collect.py` 会重新抓所有源（几分钟 + 对上游多发请求），而这里要补的信息**已经在库里**：
`intel_event.entities_json` 有 `role="subject"` 的名字，实测 12-09 起 13 条全部都有。

匹配靠 `identifier` 而不是标题：标题在 daily 里被截断过，`identifier` 是采集时写下的稳定键。

幂等：已经填了 `entity_name` 的条目不动。写回前留 `.bak-before-621`，可回滚。
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
except (AttributeError, ValueError):  # pragma: no cover
    pass

DEFAULT_LEDGER = "/srv/medradar/data/radar/radar.db"
DEFAULT_DAILY = "/srv/medradar/data/radar/daily"


def subject_by_event(ledger: Path) -> dict[str, str]:
    """`{event_id: subject_name}` for every event whose entities carry a subject."""
    out: dict[str, str] = {}
    connection = sqlite3.connect(f"file:{ledger}?mode=ro", uri=True, timeout=10)
    try:
        for event_id, entities_json in connection.execute(
                "SELECT event_id, entities_json FROM intel_event"):
            try:
                entities = json.loads(entities_json or "[]")
            except ValueError:
                continue
            for entity in entities:
                if str((entity or {}).get("role")) != "subject":
                    continue
                name = str((entity or {}).get("name") or "").strip()
                if name:
                    out[str(event_id)] = name
                    break
    finally:
        connection.close()
    return out


def subject_by_title(ledger: Path) -> dict[str, str]:
    """Fallback key: `{title: subject_name}`, for rows whose `identifier` does not carry an event id."""
    out: dict[str, str] = {}
    connection = sqlite3.connect(f"file:{ledger}?mode=ro", uri=True, timeout=10)
    try:
        for title, entities_json in connection.execute(
                "SELECT title, entities_json FROM intel_event"):
            try:
                entities = json.loads(entities_json or "[]")
            except ValueError:
                continue
            for entity in entities:
                if str((entity or {}).get("role")) != "subject":
                    continue
                name = str((entity or {}).get("name") or "").strip()
                if name and title:
                    out[str(title)] = name
                    break
    finally:
        connection.close()
    return out


def patch_day(path: Path, by_event: dict[str, str], by_title: dict[str, str],
              *, dry: bool) -> tuple[int, int]:
    """`(filled, skipped)` for one day file."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload.get("items") or []
    filled = skipped = 0
    for item in items:
        if str(item.get("entity_name") or "").strip():
            skipped += 1
            continue
        identifier = str(item.get("identifier") or "")
        event_id = identifier.split(":", 1)[1] if identifier.startswith(("ev_", "hkex:")) else identifier
        name = by_event.get(event_id) or by_title.get(str(item.get("title") or "")) or ""
        if not name:
            skipped += 1
            continue
        item["entity_name"] = name
        if not str(item.get("company") or "").strip():
            item["company"] = name
        item["entity_name_source"] = "intel_event.entities_json#subject"
        filled += 1
    if filled and not dry:
        backup = path.with_suffix(path.suffix + ".bak-before-621")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return filled, skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="backfill_daily_entity_names")
    parser.add_argument("--ledger", default=DEFAULT_LEDGER)
    parser.add_argument("--daily", default=DEFAULT_DAILY)
    parser.add_argument("--day", default="", help="只处理这一天（YYYY-MM-DD）；默认全部")
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args(argv)

    ledger = Path(args.ledger)
    daily = Path(args.daily)
    if not ledger.is_file():
        print(f"  ledger 不存在: {ledger}")
        return 1
    by_event = subject_by_event(ledger)
    by_title = subject_by_title(ledger)
    print(f"  intel_event 有 subject 的: {len(by_event):,} 条")

    paths = sorted(daily.glob("*.json"))
    if args.day:
        paths = [p for p in paths if p.stem == args.day]
    if not paths:
        print("  没有要处理的文件")
        return 0

    total_filled = total_skipped = 0
    for path in paths:
        try:
            filled, skipped = patch_day(path, by_event, by_title, dry=args.dry)
        except Exception as error:  # noqa: BLE001 - one bad day must not stop the rest
            print(f"    {path.name}: {type(error).__name__}: {str(error)[:90]}")
            continue
        if filled or skipped:
            print(f"    {path.name}: 补 {filled} · 跳过 {skipped}")
        total_filled += filled
        total_skipped += skipped
    print()
    print(f"  合计: 补 {total_filled} · 跳过 {total_skipped}"
          + ("（--dry，未写回）" if args.dry else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
