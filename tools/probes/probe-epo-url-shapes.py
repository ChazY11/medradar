"""sitemap 里的 URL 到底有几种形态，哪一种是能读出 INID 的那一页。

上一步发现 `document.html` 是个 PDF 查看器包装页，只有 <title> 和 <meta>。
PR #29 的 docstring 说「每份的前页（document.html）带完整 INID」——实测不符，
所以要么 URL 有别的变形，要么 EPO 改过。直接看 sitemap 原文。
"""

import gzip
import re
import urllib.request
from collections import Counter

UA = "MedRadar-device-intel/0.1 (research)"
SITEMAP = "https://data.epo.org/publication-server/sitemap.2026-12-09.xml.gz"


def get(url: str, timeout: int = 90) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


body = get(SITEMAP)
raw = gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body
text = raw.decode("utf-8", "replace")
print(f"  sitemap {len(raw):,} 字节")

urls = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", text)
print(f"  URL 数: {len(urls):,}")
print()

print("  === URL 的结尾形态分布 ===")
tails = Counter(u.rsplit(".", 1)[-1] for u in urls)
for tail, n in tails.most_common(10):
    print(f"    .{tail:<12} {n:>6,}")

print()
print("  === 完整 URL 样例（前 3 个）===")
for u in urls[:3]:
    print(f"    {u}")

print()
print("  === 一个完整 sitemap 条目（XML 结构）===")
blocks = re.findall(r"<url>.*?</url>", text, re.S)
for block in blocks[:2]:
    print("    " + " ".join(block.split())[:300])

print()
print("  === 同一份文件有几种 URL 变体（看 EP4595857）===")
related = [u for u in urls if "EP4595857" in u]
print(f"    匹配 {len(related)} 条:")
for u in related[:6]:
    print(f"      {u}")

print()
print("  === 试这些变体里的哪几个能拿到书目数据 ===")
import urllib.error
base = "https://data.epo.org/publication-server/rest/v1.2/publication-dates/2026-12-09/patents/EP4595857NWB1/"
for suffix in ("document.html", "document.pdf", "bibliographic-data.html",
               "index.html", "document.xml"):
    url = base + suffix
    try:
        data = get(url, timeout=60)
        kind = "gzip" if data[:2] == b"\x1f\x8b" else ("pdf" if data[:4] == b"%PDF" else "html")
        head = data[:60]
        has_inid = b"(11)" in data[:200000] or b"(54)" in data[:200000]
        print(f"    {suffix:<24} {len(data):>9,} B  {kind:<5}  INID={has_inid}  {head[:40]!r}")
    except urllib.error.HTTPError as e:
        print(f"    {suffix:<24} HTTP {e.code}")
    except Exception as e:  # noqa: BLE001
        print(f"    {suffix:<24} {type(e).__name__}: {str(e)[:60]}")
