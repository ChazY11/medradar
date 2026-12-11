"""「按计划跳过」与「真停摆」必须用两句话说，不能共用一个标签。

第 272 轮实测：`news` / `nih_grants` / `patents` 在账本里有 98 / 85 / 62 条 ok，
最晚一条是 11.8 / 35.8 小时前——它们**成功过很多次**，只是按 cadence 计划很久才跑一次。
旧文案把这三条印成「停摆/从没成功过」，把「查定时器」和「修数据源」两件事混成一件。
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tools.ops import events_status


def _row(at: datetime, source: str, ok: bool = True) -> str:
    return json.dumps({"at": at.isoformat(), "source": source, "ok": ok,
                       "found": 0, "stored": 0, "updated": 0, "note": ""})


def test_ages_separate_never_succeeded_from_halted(tmp_path):
    now = datetime.now(timezone.utc)
    ledger = tmp_path / "events_scan.jsonl"
    ledger.write_text("\n".join([
        _row(now - timedelta(hours=1), "openfda"),
        _row(now - timedelta(hours=30), "news"),        # 成功过，但很旧 → halted
        _row(now - timedelta(hours=40), "never_ok", ok=False),  # 只有失败 → never
    ]) + "\n", encoding="utf-8")

    rows = events_status._load(ledger)
    report = events_status.summarise(rows, now=now, max_age_hours=6)
    assert "news" in report["stale"] and "never_ok" in report["stale"]
    assert report["ages"]["news"] >= 6, report["ages"]
    assert "never_ok" not in report["ages"], "从未成功的源不该有年龄"