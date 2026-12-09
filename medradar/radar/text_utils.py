"""小的文本/数字渲染原语 —— 一份定义，不再各抄一份。

第 182 轮实测：`esc` 在 `medradar/radar/{daily,intel,pages,person_svg}.py` 各有**完全相同**的定义，
`n` 在其中三个模块里也各有完全相同的一份。四条一样的实现意味着四倍的改错概率——
而且它们的行为必须永远一致（同一个页面里两处计数格式不同就是缺陷）。

这两个函数被大量页面模板调用，所以本模块的约束是：**纯函数、无副作用、不 import 任何 radar 内部模块**
（避免与 pages/intel/daily 形成环）。
"""

from __future__ import annotations

import html
from typing import Any


def esc(value: Any) -> str:
    """HTML 转义。`None` 渲染成空串，而不是 "None"。"""
    return html.escape(str(value if value is not None else ""), quote=True)


def n(value: Any) -> str:
    """千分位整数。**读不出来时渲染成 `—`，不是原文、也不是空串。**

    第 182 轮踩到的坑：我先把这里写成"非数字原样返回"，三条测试立刻变红——
    页面上的判据是 `n(model["events"]) == "—"`（「这个数读不出来」必须与「这个数是 0」在视觉上分开）。
    三处原始定义的差别只在 pages.py 多了一行 `quiet.note("n@154", error)` 的旁路记录；
    合并时保留 `quiet` 这个可选旁路，行为与原来的三份完全一致。
    """
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError) as error:
        quiet = _quiet()
        if quiet is not None:
            quiet.note("n@154", error)
        return "—"


def _quiet() -> Any:
    """可选的旁路记录器。pages.py 原来在转换失败时记一条 `quiet.note`；
    这里按需取用，取不到就静默——**不 import radar 内部模块**，避免环。"""
    import sys

    module = sys.modules.get("medradar.radar.pages")
    return getattr(module, "quiet", None) if module is not None else None
