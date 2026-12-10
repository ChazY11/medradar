"""EPO 的免费通道能不能定向拿到医疗器械专利。

上一步验通了：sitemap → 周 sitemap → document.xml，XML 里有完整说明书、
权利要求、附图引用和 IPC 分类。

但抽到的那份是「废水箱和清洁设备」。要证明对 MedRadar 有用，必须能从 sitemap
里按 IPC 筛出医疗器械（A61*）而不是随机抽样。
"""

import gzip
import re
import urllib.request
from collections import Counter

UA = "MedRadar-device-intel/0.1 (research)"
SITEMAP = "https://data.epo.org/publication-server/sitemap.2026-12-09.xml.gz"
BASE = "https://data.epo.org/publication-server/rest/v1.2/publication-dates/2026-12-09/patents/"


def get(url: str, timeout: int = 90) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


body = get(SITEMAP)
raw = gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body
text = raw.decode("utf-8", "replace")
urls = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", text)
# sitemap 只列 .pdf 和 .html（每份文件两条 <loc>），不列 .xml。
# document.xml 和 document.html 同目录同名，所以从 .html 那条拼出来。
html_urls = [u for u in urls if u.endswith(".html")]
print(f"  sitemap 里 .html 条目: {len(html_urls):,}（每份文件在 sitemap 里占 pdf+html 两条）")
print()

print("  === 抽 8 份 document.xml，看 IPC 分类分布 ===")
ipc_counter: Counter[str] = Counter()
samples = html_urls[:8]
medtech = []
for url in samples:
    # sitemap 只列 pdf/html；xml 是同目录同名的另一种后缀
    xml_url = url.rsplit("/", 1)[0] + "/document.xml"
    try:
        data = get(xml_url, timeout=60)
    except Exception as e:  # noqa: BLE001
        print(f"    {url.rsplit('/', 2)[-2]:<16} {type(e).__name__}")
        continue
    doc = data.decode("utf-8", "replace")
    ipcs = re.findall(r'<classification-ipc[^>]*>\s*<text>([^<]+)</text>', doc)
    if not ipcs:
        ipcs = re.findall(r'<text>([A-H]\d{2}[A-Z]\s*\d+/\d+)</text>', doc)
    ident = url.rsplit("/", 2)[-2]
    title = re.search(r'<invention-title[^>]*>([^<]+)</invention-title>', doc)
    if not title:
        title = re.search(r'data-part="title">\s*<p[^>]*>([^<]+)</p>', doc)
    # 描述第一段
    first_p = re.search(r'<p id="p0001"[^>]*>([^<]{20,200})', doc)
    for code in ipcs[:2]:
        ipc_counter[code[:4]] += 1
    is_med = any(c.startswith("A61") for c in ipcs)
    if is_med:
        medtech.append((ident, ipcs[:2], title.group(1) if title else "?", 
                        first_p.group(1) if first_p else ""))
    print(f"    {ident:<16} IPC={','.join(ipcs[:2]) or '—':<16} "
          f"{'★ 器械' if is_med else '      '}  {(title.group(1) if title else '?')[:42]}")

print()
print(f"  === 这 8 份里 A61* 的: {len(medtech)} 份 ===")
for ident, ipcs, title, first in medtech:
    print(f"    {ident}  {','.join(ipcs)}")
    print(f"      标题: {title[:80]}")
    if first:
        print(f"      首段: {' '.join(first.split())[:110]}")

print()
print("  === IPC 大类分布（这 8 份）===")
for code, n in ipc_counter.most_common():
    print(f"    {code}  {n}")
