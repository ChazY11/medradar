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

import re
import sqlite3
from typing import Any

LEVEL_TITLE = "title"

_NOISE = re.compile(r"[™®©]")


def _tokens(text: str | None) -> list[str]:
    cleaned = _NOISE.sub(" ", str(text or "")).upper()
    return [token for token in re.split(r"[^0-9A-Z]+", cleaned) if token]


def paper_brands_for(path: str, udi_brand: str | None, *, limit: int = 8) -> list[str]:
    """把 UDI 品牌名翻成论文品牌名（`paper_brand_link`）。

    ENG-247：UDI 品牌带 `™` 与型号后缀（`WATCHMAN FLX™ Pro`），论文侧只写 `WATCHMAN`。
    规则与建表时一致——**论文品牌等于 UDI 品牌开头的连续 token 串**；
    子串不算（`LINQ` 不会翻成 `Blinq`）。查不到就返回空，调用方自行决定退化成什么。
    """
    wanted = _tokens(udi_brand)
    if not wanted:
        return []
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            rows = connection.execute(
                "SELECT paper_brand, udi_brand FROM paper_brand_link").fetchall()
        finally:
            connection.close()
    except Exception:
        # 映射表还没建（新库/测试库）：返回空，让调用方退回原始品牌。
        # **不抛错**——证据缺失不该让整页 500，这与其它证据块的口径一致。
        return []
    found: list[str] = []
    for paper_brand, mapped_brand in rows:
        head = _tokens(mapped_brand)[:len(_tokens(paper_brand))]
        if head and head == _tokens(paper_brand) and _tokens(mapped_brand)[:len(wanted)] == wanted:
            if paper_brand not in found:
                found.append(str(paper_brand))
    return found[:limit]



def links_for(path: str, brand: str | None, *, limit: int = 20) -> list[dict[str, Any]]:
    """某台器械的标题级直接研究，按年份倒序。**查不到返回空列表。**"""
    name = str(brand or "").strip()
    if not name:
        return []
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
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
            "SELECT year, paper_id, pmid, title, company, match_level, query"
            " FROM paper_device_link"
            " WHERE match_level = ? AND (lower(brand) = lower(?)"
            "   OR lower(brand) = lower(?) OR ? LIKE lower(brand) || '%')"
            " ORDER BY year DESC, paper_id LIMIT ?",
            (LEVEL_TITLE, name, name.split("™")[0].split("®")[0].strip(),
             name.split("™")[0].split("®")[0].strip(), int(limit)),
        ).fetchall()
    except Exception:
        # 表不存在（新库/测试库）时返回空：证据缺失不能让页面 500。
        return []
    # Round 747. **The row carries the search that produced it, and the page never showed it.**
    #
    # All 105 rows in paper_device_link came from twenty hand-written PRODUCT AND Company queries; the
    # query column has held them all along. A reader seeing 「5 篇标题级」 reads it as a running search, not as
    # 「someone typed one query once」. Returning it lets the block say which one, and say that it is a sample.
    return [{"year": row[0], "paper_id": row[1], "pmid": row[2], "title": row[3],
             "company": row[4], "match_level": row[5], "query": row[6]} for row in rows]


def counts_by_level(path: str) -> dict[str, int]:
    """各匹配级别各有多少条——页面必须能分开显示，不允许合并成一个「N 篇」。"""
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        rows = connection.execute(
            "SELECT match_level, COUNT(*) FROM paper_device_link GROUP BY match_level").fetchall()
    finally:
        connection.close()
    return {str(level): int(count) for level, count in rows}
