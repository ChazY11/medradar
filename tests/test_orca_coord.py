"""Orca 协调信箱的纯函数：三种「看起来像 JSON 其实不是」的输入都不能抛异常。"""

from __future__ import annotations

from tools.ops import orca_coord


def test_parse_check_reads_messages():
    payload = ('{"ok":true,"result":{"messages":[{"type":"status","body":"task task_abc123def456: go",'
               '"taskId":"task_abc123def456"}]}}')
    messages = orca_coord.parse_check(payload)
    assert len(messages) == 1 and messages[0]["type"] == "status"
    assert orca_coord.extract_task_id(messages[0]) == "task_abc123def456"


def test_parse_check_returns_empty_on_non_json():
    assert orca_coord.parse_check("orca: command not found") == []
    assert orca_coord.parse_check("") == []


def test_parse_check_returns_empty_when_fenced_or_messages_missing():
    fenced = '{"ok":false,"error":{"code":"consumer_fenced","message":"not bound"}}'
    assert orca_coord.parse_check(fenced) == []
    empty = '{"ok":true,"result":{}}'
    assert orca_coord.parse_check(empty) == []
    empty_list = '{"ok":true,"result":{"messages":[]}}'
    assert orca_coord.parse_check(empty_list) == []


def test_extract_task_id_falls_back_to_the_body():
    message = {"type": "status", "body": "please run task task_9b6a94a820d5 and report"}
    assert orca_coord.extract_task_id(message) == "task_9b6a94a820d5"
    assert orca_coord.extract_task_id({"body": "nothing here"}) == ""
    assert orca_coord.extract_task_id(None) == ""


def test_format_report_carries_all_three_values():
    text = orca_coord.format_report("task_abc123def456",
                                    "/home/medradar/orca/workspaces/x", 42)
    assert "task_abc123def456" in text
    assert "/home/medradar/orca/workspaces/x" in text
    assert "42" in text