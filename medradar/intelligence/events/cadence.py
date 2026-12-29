"""按节奏跑：某个源不必每轮都跑时，"这一轮该不该跑"由它判定。

为什么单独一个模块
------------------
第 194 轮量清了 cninfo 那 29 秒：检索（12 请求）4.6 s / 61 事件，公司名单（60 请求）11.9 s / 33 事件，
**合计只有 60 事件——这个窗口里公司名单没有净新增**。它仍有价值（曾把召回 31→61），但不必每轮都跑。

第 195 轮我直接把它塞进 `collect()`，连中两个运行期错误（`NameError: Path`、局部名 `seen` 撞上闭包里的 `seen`），
四轮实测数字自相矛盾。**所以第 196 轮先把判定做成独立、可观测、可复位的模块**，单跑验证过再接。

**约束**：只用标准库，不 import 任何仓库内部模块——它会被多个扫描车道复用。
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_STORE = "cache/cadence.json"


def store_path(base: str | Path | None = None) -> Path:
    root = Path(base or os.environ.get("MEDRADAR_RADAR_DIR", "/srv/medradar/data/radar"))
    return root / DEFAULT_STORE


def load(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8") or "{}")
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def save(path: Path, state: dict) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        return True
    except OSError:
        return False


def should_run(name: str, *, every: int, path: Path, force_reason: str = "") -> tuple[bool, str]:
    """推进一轮并判定。返回的说明**必须能被打印出来**——跳过不允许静默。

    `every=1` 永远跑；`every=3` 在第 3、6、9… 轮跑，其余跳过。计数从第 1 轮开始。
    `force_reason` 是确定性存量修复债：仍推进轮次，但本轮强制跑并留痕；下一次
    正常判定会清除该字段，恢复原节奏。
    """
    if every <= 1:
        return True, f"{name}：每轮都跑（未启用节奏）"

    state = load(path)
    entry = state.get(name) if isinstance(state.get(name), dict) else {}
    try:
        current = int(entry.get("round", 0))
    except (TypeError, ValueError):
        current = 0
    current += 1
    forced_reason = str(force_reason or "").strip()
    decision = True if forced_reason else (current % every) == 0
    state[name] = {
        "round": current,
        "last_decision": "run" if decision else "skip",
        "last_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    if forced_reason:
        state[name]["forced_reason"] = forced_reason
    saved = save(path, state)
    note = (f"{name}：第 {current} 轮，每 {every} 轮一次 → "
            + ("**跑**" if decision else "跳过")
            + (f"（repair-debt 绕过：{forced_reason}）" if forced_reason else "")
            + ("" if saved else "（计数器写不进去：本次判定只对这一次有效）"))
    return decision, note


def peek(name: str, *, every: int, path: Path) -> tuple[bool, str]:
    """只回答"**如果**现在推进一轮，会不会跑"，不写任何状态。

    预览必需：`--plan` 要能反复看而不消耗轮次，否则看一眼就把节奏打乱。
    """
    if every <= 1:
        return True, f"{name}：每轮都跑"
    state = load(path)
    entry = state.get(name) if isinstance(state.get(name), dict) else {}
    try:
        current = int(entry.get("round", 0))
    except (TypeError, ValueError):
        current = 0
    nxt = current + 1
    decision = (nxt % every) == 0
    return decision, f"{name}：将进入第 {nxt} 轮 / 每 {every} 轮 → {'跑' if decision else '跳过'}"
