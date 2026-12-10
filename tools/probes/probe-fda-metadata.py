"""测 FDA 官方 API 能不能取到 510(k) / PMA 的真实近期记录。

只读测量，不写库。目标：给「官方技术文件获取成功率」第一个真实读数。
"""

import json
import urllib.error
import urllib.parse
import urllib.request

UA = "MedRadar-device-intel/0.1 (research; contact via medradar.icu)"


def get(url: str, timeout: int = 60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return r.status, body
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:400]
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"[:200]


BASE = "https://api.fda.gov/device"

CASES = [
    ("510k 按申请人（Boston Scientific）",
     f'{BASE}/510k.json?search=applicant:+"boston+scientific"&sort=decision_date:desc&limit=3'),
    ("510k 全库最新",
     f'{BASE}/510k.json?sort=decision_date:desc&limit=3'),
    ("PMA 按申请人（Boston Scientific）",
     f'{BASE}/pma.json?search=applicant:+"boston+scientific"&sort=decision_date:desc&limit=3'),
    ("分类（product_classification）",
     f'{BASE}/classification.json?limit=2'),
    ("UDI（AccessGUDID 走 openFDA）",
     f'{BASE}/udi.json?search=brand_name:+"farapulse"&limit=3'),
]

for label, url in CASES:
    status, body = get(url)
    size = len(body) if isinstance(body, bytes) else len(str(body))
    print(f"  === {label} ===")
    print(f"      status={status}  bytes={size}")
    if status == 200:
        try:
            d = json.loads(body)
            meta = d.get("meta", {}).get("results", {})
            print(f"      命中总数 total={meta.get('total')}  · 返回 {len(d.get('results') or [])} 条")
            for row in (d.get("results") or [])[:2]:
                k = row.get("k_number") or row.get("pma_number") or row.get("product_code") or "?"
                date = row.get("decision_date") or row.get("pma_date") or ""
                dev = (row.get("device_name") or row.get("trade_name")
                       or row.get("brand_name") or "")[:44]
                print(f"        {k:<12} {date:<12} {dev}")
        except Exception as e:  # noqa: BLE001
            print(f"      解析失败: {e}")
    else:
        print(f"      {str(body)[:200]}")
    print()
