"""量 2024–2026 的空洞里到底有多少 510(k)，以及我们已有的比例。

只读。补采之前先知道工作量——否则「补一下」就是一个没有分母的说法。
"""

import json
import urllib.parse
import urllib.request

UA = "MedRadar-device-intel/0.1 (research)"
ENDPOINT = "https://api.fda.gov/device/510k.json"


def total(search: str) -> int | None:
    # FDA 的区间语法是 [A+TO+B]，`+` 必须原样到达服务端。
    # quote() 的默认 safe="" 会把它编码成 %2B，openFDA 于是返回 500。
    encoded = urllib.parse.quote(search, safe="[]+:")
    url = f"{ENDPOINT}?search={encoded}&limit=1"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return int(json.loads(r.read())["meta"]["results"]["total"])
    except Exception as e:  # noqa: BLE001
        print(f"      {type(e).__name__}: {str(e)[:80]}")
        return None


print("  按年（decision_date 区间）：")
years = {}
for year in (2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026):
    n = total(f"decision_date:[{year}-01-01+TO+{year}-12-31]")
    years[year] = n
    print(f"    {year}  {n if n is not None else '?':>8}")

print()
print("  2024-01-01 到 2026-12-31 合计：", total("decision_date:[2024-01-01+TO+2026-12-31]"))
print("  2010-06-01 之后合计（摘要 PDF 存在的范围）：", total("decision_date:[2010-06-01+TO+2026-12-31]"))
print()

# 与磁盘上的 corpus 对照
import pathlib
D = pathlib.Path("/srv/medradar/intel/corpus510k")
have = {}
for p in D.glob("*.txt"):
    s = p.stem.replace("510k_summary_", "")
    if s.startswith("K") and len(s) >= 7:
        yy = s[1:3]
        have[yy] = have.get(yy, 0) + 1
print("  磁盘上已有的 K 号（按两位年份）：")
for yy in ("19", "20", "21", "22", "23", "24", "25", "26"):
    print(f"    20{yy}  {have.get(yy, 0):>7,}")
print()
if years.get(2024) and have.get("24") is not None:
    print(f"  2024 年缺口: FDA 有 {years[2024]:,}，磁盘有 {have.get('24', 0):,}")
if years.get(2025) and have.get("25") is not None:
    print(f"  2025 年缺口: FDA 有 {years[2025]:,}，磁盘有 {have.get('25', 0):,}")
if years.get(2026) and have.get("26") is not None:
    print(f"  2026 年缺口: FDA 有 {years[2026]:,}，磁盘有 {have.get('26', 0):,}")
