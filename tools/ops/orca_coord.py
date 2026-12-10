"""Orca 协调信箱的纯函数：解析 `check` 输出、取 task id、拼回报正文。

为什么需要这些小函数（第 264 轮实测）
------------------------------------
我们自己驱动 Orca 时，连续踩到三处「JSON 长得不像想象」：

1. `check --json` 在**没有消息**时返回 `{"ok":true,"result":{"messages":[]}}`，
   而在**调用方不是 Run 的 consumer** 时返回 `{"ok":false,"error":{"code":"consumer_fenced"}}`——
   两者都不是消息数组，直接 `[...]` 取值会抛 `KeyError`。
2. `task-create` 的输出是**带缩进的 JSON**，我第一版用 `grep '"taskId":"…"'` 匹配，
   因为冒号后有空格而抓空，导致 `dispatch --task` 收到空值。
3. 任务 id 有时只出现在**消息正文**里（`"body":"task task_3417…: …"`），需要在文本里认出来。

这三件事都不需要网络、不需要 Orca 运行时就能测——所以它们是纯函数，且**不抛异常**：
调用方拿到 `[]` 或 `""` 才知道「没有」，而不是让整轮崩掉。
"""

from __future__ import annotations

import json
import re

_TASK_ID = re.compile(r"\btask_[0-9a-f]{6,}\b")


def parse_check(output: str) -> list[dict]:
    """把 `orca orchestration check --json` 的输出解析成消息列表。

    容错三件事：非 JSON、`ok:false`、缺 `messages`——都返回 `[]`。
    """
    if not output:
        return []
    start = output.find("{")
    if start < 0:
        return []
    try:
        payload = json.loads(output[start:])
    except json.JSONDecodeError:
        return []
    if not isinstance(payload, dict) or not payload.get("ok"):
        return []
    result = payload.get("result")
    if not isinstance(result, dict):
        return []
    messages = result.get("messages")
    if not isinstance(messages, list):
        return []
    return [message for message in messages if isinstance(message, dict)]


def extract_task_id(message: dict) -> str:
    """从消息里找任务 id：先看结构化字段，再看正文里的 `task_…`。"""
    if not isinstance(message, dict):
        return ""
    for key in ("taskId", "task_id", "task"):
        value = message.get(key)
        if isinstance(value, str) and _TASK_ID.fullmatch(value.strip()):
            return value.strip()
    body = message.get("body")
    if isinstance(body, str):
        found = _TASK_ID.search(body)
        if found:
            return found.group(0)
    return ""


def format_report(task_id: str, workdir: str, received_bytes: int) -> str:
    """`worker_done` 的正文：三个值必须都在，否则协调者无法复核。"""
    return (f"task {task_id or 'unknown'} finished in {workdir}; "
            f"received {int(received_bytes)} bytes of injected task text")
