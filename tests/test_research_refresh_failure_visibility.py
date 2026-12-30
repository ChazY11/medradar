"""Research refresh must expose every failed subject and return non-zero when any item fails."""
from __future__ import annotations

import json
from types import SimpleNamespace

from medradar.radar import cli


def _stats(failed: bool = True):
    items = [{"subject": f"K00000{i}", "report_id": f"device:K00000{i}:new"} for i in range(1, 8)]
    if failed:
        items.extend([
            {"subject": "ev_b8ee118c819d0b532a341588", "error": "OperationalError: first failure"},
            {"subject": "ev_5a86e571a3660051ec7f0117", "error": "OperationalError: second failure"},
        ])
    return {"candidates": len(items), "regenerated": len(items) - (2 if failed else 0),
            "failed": 2 if failed else 0, "items": items}


def _call(tmp_path, monkeypatch, *, failed: bool, as_json: bool):
    db = tmp_path / "radar.db"
    seen = {}

    def fake_refresh(ledger, reference, **kwargs):
        seen.update({"ledger": ledger, "reference": reference, **kwargs})
        return _stats(failed=failed)

    monkeypatch.setattr(cli, "radar_paths", lambda data_dir: SimpleNamespace(ledger=str(db)))
    monkeypatch.setattr(cli, "ensure_research_tables", lambda ledger: None)
    monkeypatch.setattr(cli, "refresh_reports", fake_refresh)
    argv = ["--data-dir", str(tmp_path), "research-refresh", "--reference", "unused.db", "--limit", "25", "--oldest"]
    if as_json:
        argv.append("--json")
    code = cli.main(argv)
    return code, seen


def test_failed_refresh_returns_nonzero_and_prints_failures_beyond_first_five(tmp_path, monkeypatch, capsys):
    code, seen = _call(tmp_path, monkeypatch, failed=True, as_json=False)
    output = capsys.readouterr().out
    assert code == 1
    assert seen["ledger"].endswith("radar.db") and seen["oldest_first"] is True and seen["limit"] == 25
    assert "候选 9 条 → 重生成 7 · 失败 2" in output
    assert "ev_b8ee118c819d0b532a341588" in output and "first failure" in output
    assert "ev_5a86e571a3660051ec7f0117" in output and "second failure" in output


def test_failed_refresh_json_preserves_items_and_returns_nonzero(tmp_path, monkeypatch, capsys):
    code, _ = _call(tmp_path, monkeypatch, failed=True, as_json=True)
    payload = json.loads(capsys.readouterr().out)
    assert code == 1 and payload["failed"] == 2 and payload["regenerated"] == 7
    assert [item["subject"] for item in payload["items"] if item.get("error")] == [
        "ev_b8ee118c819d0b532a341588", "ev_5a86e571a3660051ec7f0117"]


def test_successful_refresh_still_returns_zero(tmp_path, monkeypatch, capsys):
    code, _ = _call(tmp_path, monkeypatch, failed=False, as_json=False)
    assert code == 0 and "失败 0" in capsys.readouterr().out
