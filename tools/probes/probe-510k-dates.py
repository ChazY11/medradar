"""能不能一次把 510(k) 的 k_number 与 decision_date 全拉下来。

只读。如果 43 页能拿完 42,518 个编号的日期，那「页面上没有批准日期」就只是一个没接线的问题，
不是数据不可得。
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "MedRadar-device-intel/0.1 (research)"
ENDPOINT = "https://api.fda.gov/device/510k.json"


def page(skip: int, limit: int = 999) -> dict | None:
    url = f"{ENDPOINT}?search=decision_date:[1990-01-01+TO+2026-12-31]&limit={limit}&skip={skip}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = e.read()[:200]
        print(f"    skip={skip} HTTP {e.code}: {body}")
        return None
    except Exception as e:  # noqa: BLE001
        print(f"    skip={skip} {type(e).__name__}: {str(e)[:120]}")
        return None


print("  === 第一页：能拿到什么字段 ===")
first = page(0)
if first is None:
    raise SystemExit("第一页就失败")
meta = first["meta"]["results"]
print(f"    total={meta['total']:,}  ·  本页 {len(first['results'])} 条")
row = first["results"][0]
print(f"    单条的字段: {sorted(row)}")
print(f"    样例: k_number={row.get('k_number')}  decision_date={row.get('decision_date')}  "
      f"device_name={str(row.get('device_name'))[:40]}")

print()
print("  === 分页速度实测（连续 3 页）===")
start = time.monotonic()
got = len(first["results"])
for skip in (999, 1998):
    d = page(skip)
    if d:
        got += len(d["results"])
elapsed = time.monotonic() - start
print(f"    3 页共 {got:,} 条，耗时 {elapsed:.1f}s  →  {got / elapsed:.0f} 条/秒")

print()
print("  === 全量的估计 ===")
total = meta["total"]
pages = (total + 998) // 999
print(f"    {total:,} 条 ÷ 999 = {pages} 页")
print(f"    按实测速度约 {pages * (elapsed / 3):.0f} 秒 = {pages * (elapsed / 3) / 60:.1f} 分钟")
print(f"    存成 k_number→decision_date 的 JSON，约 {total * 30 / 1024 / 1024:.1f} MB")
