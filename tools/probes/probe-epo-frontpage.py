"""看 EPO 前页的真实 HTML 结构，把 INID 提取改对。

上一步 4 个阶段前 3 个成功，第 4 个我的正则 `\\(\\s*11\\s*\\)` 一条都没匹配。
这份文件是 B1 授权（EP4595857NWB1），PR #29 的 docstring 说三种布局都存在，
所以直接看真东西而不是猜。
"""

import re
import urllib.request

UA = "MedRadar-device-intel/0.1 (research)"
URL = ("https://data.epo.org/publication-server/rest/v1.2/publication-dates/"
       "2026-12-09/patents/EP4595857NWB1/document.html")

req = urllib.request.Request(URL, headers={"User-Agent": UA})
with urllib.request.urlopen(req, timeout=90) as r:
    page = r.read().decode("utf-8", "replace")

print(f"  页面 {len(page):,} 字符  {URL.rsplit('/', 2)[-2]}")
print()

print("  === INID 码在页面里出现的形态（前 12 个不同上下文）===")
seen = set()
for m in re.finditer(r".{60}\(\s*(\d{2})\s*\).{80}", page):
    code = m.group(1)
    if code in seen or code not in ("11", "12", "21", "22", "30", "43", "45", "51", "52", "54", "57", "71", "72", "73"):
        continue
    seen.add(code)
    print(f"    ({code}) …{' '.join(m.group(0).split())[:130]}")

print()
print("  === 关键 class 出现次数 ===")
for cls in ("ci1", "ci2", "ci3", "abstract", "title", "patent-number", "biblio"):
    print(f"    {cls:<16} {page.count(cls)} 次")

print()
print("  === <title> 与 <h1> ===")
for tag in ("title", "h1"):
    m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", page, re.S | re.I)
    if m:
        print(f"    <{tag}> {' '.join(m.group(1).split())[:110]}")

print()
print("  === 找 'EP4595857' 附近的文本 ===")
for m in list(re.finditer(r"EP\s*4\s*595\s*857", page))[:3]:
    start = max(0, m.start() - 100)
    print(f"    …{' '.join(page[start:m.start() + 140].split())[:200]}")

print()
print("  === 页面前 30 行（去掉空行）===")
lines = [ln.strip() for ln in page.splitlines() if ln.strip()]
for line in lines[:30]:
    print(f"    {line[:110]}")
