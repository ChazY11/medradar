"""把「论文里的品牌名」与「UDI 里的品牌名」的对应关系**算成一张表**，而不是写在代码里。

为什么必须落成数据（ENG-246 实测）
--------------------------------
```
brand            精确  包含   样例 UDI 品牌
AMPLATZER           0   183   AMPLATZER™ | Amplatzer Piccolo™
AZURION            22    22   Azurion
FARAPULSE           0     0   （UDI 里根本没有这个名字）
FREESTYLE LIBRE     7    49   FreeStyle Libre | FreeStyle Libre 14 day
LINQ                0    26   Blinq | CareLink SmartSync™ LINQ II™ …
MICRA               0     7   CHEMSTRIP MICRAL URINE TEST STRIPS | Micra™
WATCHMAN            0    31   WATCHMAN FLX™ | WATCHMAN FLX™ Pro
```

三条从数据里读出来的结论：

1. **精确匹配几乎全废**（9 个品牌里只有 2 个能精确对上），因为 UDI 品牌名带 `™` 和型号后缀；
2. **朴素子串匹配会造假阳性**：`LINQ` 命中 `Blinq`、`MICRA` 命中 `CHEMSTRIP MICRAL`——
   这正是 232 轮「品牌名撞常用词」的同一形状；
3. **有的品牌在 UDI 里根本不存在**（`FARAPULSE` 0 行，器械按 FARAWAVE/FARADRIVE 注册），
   这类在任何 UDI 页面上都不该出现 Level B——**不是没匹配上，是本来就不该有**。

所以规则写死成一条可复核的判据：**归一化后用「首词精确」**——把 UDI 品牌按非字母数字切成 token，
要求论文品牌等于**开头连续的 token 串**。`WATCHMAN FLX™` → 首词 `WATCHMAN` ✓；`Blinq` → `BLINQ` ✗。

用法：
    python tools/ops/build_brand_links.py --db /srv/medradar/reference_slim.db
    python tools/ops/build_brand_links.py --db … --show WATCHMAN
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys

SCHEMA = """
CREATE TABLE IF NOT EXISTS paper_brand_link (
    paper_brand  TEXT NOT NULL,      -- paper_device_link.brand
    udi_brand    TEXT NOT NULL,      -- udi_device.brand_name（原样）
    match_rule   TEXT NOT NULL,      -- 'head_tokens'：论文品牌 == UDI 品牌开头的 token 串
    evidence     TEXT NOT NULL,      -- 归一化后的比较文本，便于人工复核
    PRIMARY KEY (paper_brand, udi_brand)
);
CREATE INDEX IF NOT EXISTS idx_pbl_paper ON paper_brand_link(paper_brand);
"""

#: 商标符号与标点不影响身份，归一化时去掉。
_NOISE = re.compile(r"[™®©]")


def normalise(text: str) -> str:
    return " ".join(_NOISE.sub(" ", str(text or "")).upper().split())


def tokens(text: str) -> list[str]:
    return [token for token in re.split(r"[^0-9A-Z]+", normalise(text)) if token]


def head_matches(paper_brand: str, udi_brand: str) -> tuple[bool, str]:
    """论文品牌是否等于 UDI 品牌**开头连续的 token 串**。

    只允许开头对齐：`WATCHMAN` 命中 `WATCHMAN FLX`，但 `LINQ` 不命中 `BLINQ`，
    `MICRA` 不命中 `CHEMSTRIP MICRAL`——后者是子串，不是身份。
    """
    wanted = tokens(paper_brand)
    have = tokens(udi_brand)
    if not wanted or not have or len(wanted) > len(have):
        return False, ""
    matched = have[:len(wanted)] == wanted
    return matched, f"{' '.join(wanted)} vs {' '.join(have[:len(wanted)])}"


def build(db: str) -> dict[str, int]:
    connection = sqlite3.connect(db)
    connection.executescript(SCHEMA)
    paper_brands = [row[0] for row in connection.execute(
        "SELECT DISTINCT brand FROM paper_device_link ORDER BY 1")]
    udi_brands = [row[0] for row in connection.execute(
        "SELECT DISTINCT brand_name FROM udi_device WHERE brand_name IS NOT NULL"
        " AND brand_name <> ''")]
    written = 0
    for paper_brand in paper_brands:
        for udi_brand in udi_brands:
            ok, evidence = head_matches(paper_brand, udi_brand)
            if not ok:
                continue
            cursor = connection.execute(
                "INSERT OR IGNORE INTO paper_brand_link VALUES (?,?,?,?)",
                (paper_brand, udi_brand, "head_tokens", evidence))
            written += cursor.rowcount
    connection.commit()
    connection.close()
    return {"paper_brands": len(paper_brands), "udi_brands": len(udi_brands), "links": written}


def show(db: str, brand: str) -> list[tuple[str, str]]:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = connection.execute(
        "SELECT udi_brand, evidence FROM paper_brand_link WHERE paper_brand = ?"
        " ORDER BY udi_brand", (brand,)).fetchall()
    connection.close()
    return [(str(a), str(b)) for a, b in rows]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="build_brand_links")
    parser.add_argument("--db", required=True)
    parser.add_argument("--show", default="")
    args = parser.parse_args(argv)

    if args.show:
        rows = show(args.db, args.show)
        print(f"  {args.show}: {len(rows)} 条 UDI 品牌")
        for udi_brand, evidence in rows[:12]:
            print(f"    {udi_brand[:44]:44s} {evidence}")
        return 0

    stats = build(args.db)
    print(f"  论文品牌 {stats['paper_brands']} · UDI 品牌 {stats['udi_brands']:,} · "
          f"新写入映射 {stats['links']} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
