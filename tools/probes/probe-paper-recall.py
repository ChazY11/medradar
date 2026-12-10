"""欧洲 PMC 对真实器械名的召回实测（ENG-233）。

上一轮量出：本地语料只有 **5,862 篇**，而词表级品牌名匹配是噪声。
所以「论文→器械」这条路必须先量召回：**用真实器械名去 European PMC 检索，到底能拿回多少篇、其中多少真的在说这台器械。**

判据分三层，逐层收紧，每层都给数：

```
A  检索命中数            query 里同时出现「品牌名」和「厂商名」
B  标题含品牌名          标题里出现，才可能是「以它为主角」的研究
C  标题含品牌名 + 年份   再要求有出版年，能进时间线
```

用法：
    python tools/probes/probe-paper-recall.py                 # 默认 6 台器械
    python tools/probes/probe-paper-recall.py --limit 3
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
UA = "Mozilla/5.0 (compatible; MedRadar-device-intel/0.1)"

#: 真实器械 + 真实厂商，覆盖不同规模：既有 FARAPULSE 这种巨头新品，也有 LIGHT ADJUSTABLE LENS 这种垂直产品。
DEVICES = (
    ("FARAPULSE", "Boston Scientific"),
    ("WATCHMAN", "Boston Scientific"),
    ("AGENT DCB", "Boston Scientific"),
    ("POLARX", "Boston Scientific"),
    ("MICRA", "Medtronic"),
    ("LINQ", "Medtronic"),
    ("MITRACLIP", "Abbott"),
    ("AMPLATZER", "Abbott"),
    ("FREESTYLE LIBRE", "Abbott"),
    ("CARESCAPE", "GE HealthCare"),
    ("VIVID", "GE HealthCare"),
    ("AZURION", "Philips"),
    ("INTELLIVUE", "Philips"),
    ("EPIQ", "Philips"),
)


def search(query: str, page_size: int = 25, *, attempts: int = 3) -> dict:
    """一次检索，失败重试三次（1s/3s/7s 退避）。

    ENG-233 实测：不加退避时同一份样本两次跑出三个不同结果（Timeout / HTTPError / 0 命中），
    所以「跑一次的数」不能当基线——必须先让探针自己稳定下来。
    """
    url = f"{BASE}?" + urllib.parse.urlencode({
        "query": query, "format": "json", "pageSize": page_size, "resultType": "lite"})
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.load(response)
        except Exception as error:                 # 超时 / 429 / 5xx 都重试
            last = error
            if attempt + 1 < attempts:
                time.sleep((2 ** attempt) + 0.5)
    raise last if last else RuntimeError("search failed")


def probe(brand: str, company: str) -> dict:
    quoted = f'"{brand}"'
    both = search(f'{quoted} AND "{company}"')
    hits_all = int(both.get("hitCount") or 0)
    records = (both.get("resultList") or {}).get("result") or []

    def titled(hit: dict) -> bool:
        return brand.lower() in str(hit.get("title") or "").lower()

    in_title = [r for r in records if titled(r)]
    with_year = [r for r in in_title if str(r.get("pubYear") or "").strip()]
    return {
        "device": brand,
        "company": company,
        "hits": hits_all,
        "returned": len(records),
        "title_has_brand": len(in_title),
        "title_has_brand_and_year": len(with_year),
        "samples": [(r.get("pmid") or r.get("id"), str(r.get("pubYear") or "?"),
                     str(r.get("title") or "")[:80]) for r in in_title[:3]],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="probe-paper-recall")
    parser.add_argument("--limit", type=int, default=len(DEVICES))
    args = parser.parse_args(argv)

    rows = []
    for brand, company in DEVICES[:args.limit]:
        try:
            rows.append(probe(brand, company))
        except Exception as error:                      # 网络错误如实报，不静默当 0
            rows.append({"device": brand, "company": company, "error": type(error).__name__})

    print(f"  {'器械':22s} {'厂商':18s} {'命中':>7s} {'标题含':>6s} {'含+年':>6s}")
    for row in rows:
        if "error" in row:
            print(f"  {row['device']:22s} {row['company']:18s}  查询失败：{row['error']}")
            continue
        print(f"  {row['device']:22s} {row['company']:18s} {row['hits']:>7,} "
              f"{row['title_has_brand']:>6} {row['title_has_brand_and_year']:>6}")
        for pmid, year, title in row["samples"]:
            print(f"      {year}  {pmid}  {title}")

    ok = [r for r in rows if "error" not in r]
    if ok:
        print()
        print(f"  {len(ok)} 台器械：检索命中合计 {sum(r['hits'] for r in ok):,}，"
              f"标题含品牌名合计 {sum(r['title_has_brand'] for r in ok)}，"
              f"其中带出版年 {sum(r['title_has_brand_and_year'] for r in ok)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
