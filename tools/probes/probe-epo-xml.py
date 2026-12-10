"""document.xml 与 document.html 里到底有什么书目数据。

上一步：document.html 的 INID=True（116KB），document.xml 83,985 字节是 XML。
XML 比 HTML 稳，先看它。
"""

import re
import urllib.request

UA = "MedRadar-device-intel/0.1 (research)"
BASE = ("https://data.epo.org/publication-server/rest/v1.2/publication-dates/"
        "2026-12-09/patents/EP4595857NWB1/")


def get(url: str, timeout: int = 90) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


print("  === document.xml（83,985 字节）===")
xml = get(BASE + "document.xml").decode("utf-8", "replace")
print(f"  {len(xml):,} 字符")
lines = [ln for ln in xml.splitlines() if ln.strip()]
print(f"  {len(lines):,} 非空行")
print("  前 24 行:")
for line in lines[:24]:
    print(f"    {line[:120]}")

print()
print("  === XML 里的标签名统计（前 16 个）===")
from collections import Counter
tags = Counter(re.findall(r"<([a-zA-Z][\w.-]*)", xml))
for tag, n in tags.most_common(16):
    print(f"    {tag:<28} {n:>5}")

print()
print("  === 找书目关键字段 ===")
for probe in ("invention-title", "applicant", "inventor", "abstract",
              "classification-ipc", "publication-reference", "application-reference",
              "document-id", "date", "country", "doc-number"):
    n = xml.count(f"<{probe}")
    print(f"    <{probe:<26} {n:>4} 次")

print()
print("  === 抽 title / applicant / abstract 的真实内容 ===")
for tag in ("invention-title", "applicant-name", "name", "abstract"):
    ms = list(re.finditer(rf"<{tag}[^>]*>(.*?)</{tag}>", xml, re.S))
    for m in ms[:2]:
        text = " ".join(m.group(1).split())
        if text and not text.startswith("<"):
            print(f"    <{tag}> {text[:120]}")

print()
print("  === document.html 里的 INID 上下文（(11)(21)(22)(43)(54)(71)）===")
html = get(BASE + "document.html").decode("utf-8", "replace")
for code in ("11", "21", "22", "43", "54", "71", "72", "57"):
    ms = list(re.finditer(r"\(\s*" + code + r"\s*\)", html))
    if not ms:
        print(f"    ({code}) 未出现")
        continue
    m = ms[0]
    ctx = " ".join(html[max(0, m.start() - 40):m.start() + 160].split())
    print(f"    ({code}) ×{len(ms)}  …{ctx[:150]}")
