"""读 `paper_device_link`：论文与器械的**标题级直接研究**关系。

为什么不放进 `device_view.py`
---------------------------
ENG-237 实测：直接往 1,400 行的 `device_view.py` 里插这个查询，两次都把 `paper_history` 的结构改坏
（一次把模块级函数塞进函数体，一次把 `if` 分支挤掉，导入直接 SyntaxError）。所以先做成独立模块：
**它自己能测、能验、能上线**，等稳定了再由 `device_view` 引用——顺序反过来就是在脆弱文件上做实验。

两条硬约束（都来自实测，不是喜好）
--------------------------------
1. **只有 title 级**。236 轮量过摘要级：命中是标题级的 2–8 倍，但抽样全是「品类提及」
   （`Leadless pacemakers … Micra …`），信噪比比标题级差得多。所以本模块**只读 `match_level='title'`**；
2. **0 就是 0**。查不到返回空列表，不返回占位内容、不返回「相关研究」这种模糊口径。
   页面上写「标题级直接研究 0 篇」比写「相关研究若干」有用。
"""

from __future__ import annotations

import sqlite3
from typing import Any

LEVEL_TITLE = "title"


def links_for(path: str, brand: str | None, *, limit: int = 20) -> list[dict[str, Any]]:
    """某台器械的标题级直接研究，按年份倒序。**查不到返回空列表。**"""
    name = str(brand or "").strip()
    if not name:
        return []
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        # Round 643. **The two sides spell the same product differently.**
        #
        # `paper_device_link.brand` comes from the paper side and is a bare brand token (`WATCHMAN`); the register
        # spells the model out (`WATCHMAN FLX™ Pro`, `WATCHMAN FLX™`, `WATCHMAN®`, `WATCHMAN® Access System`).
        # An exact match therefore found nothing for 8 of the 9 brands in that table — measured 2026-12-10:
        #
        #     WATCHMAN        20 title-level links   exact match in udi_device: 0
        #     MICRA           18                     exact: 0
        #     FREESTYLE LIBRE 16                     exact: 0
        #     POLARX          12                     exact: 0
        #     AMPLATZER       11                     exact: 0
        #     FARAPULSE       10                     exact: 0
        #
        # The register's own strings are what a reader typed into the device page, so the link has to be made
        # from **this** side: a register brand that starts with the paper-side token. Prefix only — a substring
        # match would join `FREESTYLE` (Medtronic hip implants, 38 devices) to Abbott's `FreeStyle` glucose meter,
        # which is a different product from a different company.
        rows = connection.execute(
            "SELECT year, paper_id, pmid, title, company, match_level"
            " FROM paper_device_link"
            " WHERE match_level = ? AND (lower(brand) = lower(?)"
            "   OR lower(brand) = lower(?) OR ? LIKE lower(brand) || '%')"
            " ORDER BY year DESC, paper_id LIMIT ?",
            (LEVEL_TITLE, name, name.split("™")[0].split("®")[0].strip(),
             name.split("™")[0].split("®")[0].strip(), int(limit)),
        ).fetchall()
    finally:
        connection.close()
    return [{"year": row[0], "paper_id": row[1], "pmid": row[2], "title": row[3],
             "company": row[4], "match_level": row[5]} for row in rows]


def counts_by_level(path: str) -> dict[str, int]:
    """各匹配级别各有多少条——页面必须能分开显示，不允许合并成一个「N 篇」。"""
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        rows = connection.execute(
            "SELECT match_level, COUNT(*) FROM paper_device_link GROUP BY match_level").fetchall()
    finally:
        connection.close()
    return {str(level): int(count) for level, count in rows}
