"""Re-key `openfda_recall` events written with the pre-#926 date logic.

Before round 347 the recall event builder set BOTH `event_date` and `source_published_at` to
`event_date_posted` (the day FDA published the record), so every recall event in the ledger said it
"happened" on its publication day, and its event_id was hashed from that wrong date. Event ids are
derived from type + date + parties, so correcting the date means the row has to be re-keyed:
upsert the corrected event, then delete the old row.

Measured on production 2026-12-14: 133 `openfda_recall` events, ALL with
`event_date == source_published_at`. Example — TREO (Z-0611-2027):

    event_date_initiated = 2026-11-03   (firm started the recall — event_date)
    event_date_posted    = 2026-12-04   (FDA published — source_published_at)

Usage:
    python tools/ops/rekey_recall_events.py --store /srv/medradar/data/radar/radar.db --dry
    python tools/ops/rekey_recall_events.py --store /srv/medradar/data/radar/radar.db
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from medradar.intelligence.events import regulatory  # noqa: E402
from medradar.intelligence.events.store import EventStore  # noqa: E402

OPENFDA_URL = "https://api.fda.gov/device/recall.json"


def old_row_number(extra_json: str | None) -> str | None:
    """The recall_number stored in a row's extra_json (may be blank for malformed rows)."""
    try:
        return (json.loads(extra_json or "{}").get("recall_number") or None)
    except ValueError:
        return None


def fetch_recall(number: str, *, timeout: int = 30) -> dict[str, Any] | None:
    """One openFDA recall record by product_res_number (its product-record number)."""
    query = OPENFDA_URL + "?" + urllib.parse.urlencode(
        {"search": f'product_res_number:"{number}"', "limit": 1})
    with urllib.request.urlopen(query, timeout=timeout) as response:
        payload = json.load(response)
    results = payload.get("results") or []
    return results[0] if results else None


def rekey(store_path: str, *, fetch: Callable[[str], dict[str, Any] | None] = fetch_recall,
          limit: int | None = None, dry: bool = False, window: int = 3650) -> dict[str, int]:
    """Return counts: examined / rekeyed / skipped / failed."""
    counts = {"examined": 0, "rekeyed": 0, "unchanged": 0, "failed": 0, "collided": 0}
    with EventStore(store_path) as store:
        rows = store.connection.execute(
            "SELECT event_id, event_date, source_published_at, extra_json, first_detected_at "
            "FROM intel_event WHERE source_id='openfda_recall' ORDER BY event_date DESC").fetchall()
        for old_id, old_date, old_published, extra_json, old_first_detected in rows:
            if limit is not None and counts["examined"] >= limit:
                break
            counts["examined"] += 1
            try:
                extra = json.loads(extra_json or "{}")
            except ValueError:
                extra = {}
            number = str(extra.get("recall_number") or "").strip()
            _restored_this = False
            if not number:
                # 第 350 轮。**召回与 MAUDE 同日同厂 → 同一个 event_id，后写的把前一行覆盖了。**
                # 实测 ev_d60555…：title/extra 是 MAUDE 51243983（Tandem，2026-10-30），
                # source_id 却是 openfda_recall，evidence 里两条 URL 都在：
                #   recall.json?search=product_res_number:Z-0316-2027  ← 召回号只在这里
                #   event.json?search=mdr_report_key:51243983
                # 召回号从 evidence 里抠出来，重建召回事件（修正日期 = 发起日），
                # 并把这一行恢复成 MAUDE 身份（source_id、只留 event.json 证据）。
                _row = store.connection.execute(
                    "SELECT evidence_json FROM intel_event WHERE event_id=?", (old_id,)).fetchone()
                _mt = re.search(r"product_res_number:([A-Za-z0-9-]+)", (_row or [""])[0] or "")
                if not _mt or not extra.get("mdr_report_key"):
                    counts["failed"] += 1
                    continue
                number = _mt.group(1)
                _restored_this = True
                counts["restored"] = counts.get("restored", 0) + 1
                if not dry:
                    _ev = []
                    try:
                        _ev = json.loads(_row[0] or "[]")
                    except ValueError:
                        _ev = []
                    _keep = [e for e in _ev if isinstance(e, dict) and "event.json" in str(e.get("url") or "")]
                    store.connection.execute(
                        "UPDATE intel_event SET source_id='openfda_maude', evidence_json=?, "
                        "content_signature=NULL WHERE event_id=?",
                        (json.dumps(_keep, ensure_ascii=False), old_id))
                    store.connection.commit()
            try:
                raw = fetch(number)
            except Exception:  # noqa: BLE001 - one failed lookup must not stop the run
                counts["failed"] += 1
                continue
            if not raw:
                counts["failed"] += 1
                continue
            events = regulatory._events_from_recall([raw], window=window)
            if not events:
                counts["failed"] += 1
                continue
            new = events[0]
            if new.event_id == old_id:
                counts["unchanged"] += 1
                continue
            if _restored_this:
                # 这一行是 MAUDE，别删；只新增一条日期正确的召回事件。
                # first_detected_at 沿用**原合并行**的首次发现时间——新插入会是今天，延迟就错成 0 天。
                if not dry:
                    store.upsert(new, source_id="openfda_recall")
                    if old_first_detected:
                        store.connection.execute(
                            "UPDATE intel_event SET first_detected_at=? WHERE event_id=?",
                            (old_first_detected, new.event_id))
                        store.connection.commit()
                counts["rekeyed"] += 1
                time.sleep(0.25)
                continue
            # 第 347 轮实测（133 条生产数据）：**新 event_id 会与库里另一行相撞**。
            # event_id = 类型 + 日期 + 参与方——同一家厂商同一天发起的两条召回算出同一个 id。
            # 第一次跑没检查，upsert 把那一行覆盖成另一条召回，随后 delete 旧行，**5 条召回从库里消失**
            # （Z-0331/0332/0358/0361/0568-2027，已用备份补回）。撞了就不动：记为 collided，
            # 两条都留着，等合并语义定下来（「一次召回行动」与「一条产品记录」怎么在事件 id 上区分）。
            clash = store.connection.execute(
                "SELECT event_id, extra_json, evidence_json, first_detected_at "
                "FROM intel_event WHERE event_id=? AND event_id<>?", (new.event_id, old_id)
            ).fetchone()
            if clash:
                # 同厂同日 → 按 schema 的 event_id 规则就是**同一个事件**（如 AVID 2026-09-08 的
                # Z-0282 / Z-0331 / Z-0358 是三条产品记录、一次召回行动）。不丢数据、也不硬改 id：
                # 把旧行的召回号并入已有事件的 extra.recall_numbers，证据做并集，first_detected 取最早，
                # 然后删旧行。读 extra.recall_number 的老读者仍拿到第一个号。
                _ce = {}
                try:
                    _ce = json.loads(clash[1] or "{}")
                except ValueError:
                    _ce = {}
                _ce_old = {}
                try:
                    _ce_old = json.loads(extra_json or "{}")
                except ValueError:
                    _ce_old = {}
                _nums = list(_ce.get("recall_numbers") or [])
                # 已有行自己的 recall_number 也要进列表（第一版漏了它，只并进旧行那个号）
                for _candidate in (_ce.get("recall_number"),
                                   _ce_old.get("recall_number"), old_row_number(extra_json)):
                    if _candidate and _candidate not in _nums:
                        _nums.append(str(_candidate))
                if _nums:
                    _ce["recall_numbers"] = _nums
                _ce.setdefault("recall_number", old_row_number(extra_json) or _ce_old.get("recall_number"))
                _old_ev = []
                try:
                    _old_ev = json.loads((store.connection.execute(
                        "SELECT evidence_json FROM intel_event WHERE event_id=?", (old_id,)).fetchone() or [None])[0] or "[]")
                except ValueError:
                    _old_ev = []
                _new_ev = []
                try:
                    _new_ev = json.loads(clash[2] or "[]")
                except ValueError:
                    _new_ev = []
                _seen = {str(e.get("url") or "") for e in _new_ev if isinstance(e, dict)}
                for e in _old_ev:
                    if isinstance(e, dict) and str(e.get("url") or "") not in _seen:
                        _new_ev.append(e)
                _first = clash[3] or old_first_detected
                if clash[3] and old_first_detected and old_first_detected < clash[3]:
                    _first = old_first_detected
                if not dry:
                    store.connection.execute(
                        "UPDATE intel_event SET extra_json=?, evidence_json=?, first_detected_at=?, "
                        "content_signature=NULL WHERE event_id=?",
                        (json.dumps(_ce, ensure_ascii=False), json.dumps(_new_ev, ensure_ascii=False),
                         _first, clash[0]))
                    store.connection.execute("DELETE FROM intel_event WHERE event_id=?", (old_id,))
                    store.connection.commit()
                counts["merged"] = counts.get("merged", 0) + 1
                continue
            if not dry:
                store.upsert(new, source_id="openfda_recall")
                if old_first_detected:
                    # 新行是 insert，first_detected_at 会被写成现在——那是**迁移时刻**，不是发现时刻。
                    # 实测 128 行被重置成今天，延迟统计随之失真。保留旧值。
                    store.connection.execute(
                        "UPDATE intel_event SET first_detected_at=? WHERE event_id=?",
                        (old_first_detected, new.event_id))
                store.connection.execute(
                    "DELETE FROM intel_event WHERE event_id=?", (old_id,))
                store.connection.commit()
            counts["rekeyed"] += 1
            time.sleep(0.25)  # openFDA without a key allows 240 requests/min
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", required=True, help="radar.db path")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args(argv)
    counts = rekey(args.store, limit=args.limit, dry=args.dry)
    print("  rekey_recall_events:", " ".join(f"{k}={v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
