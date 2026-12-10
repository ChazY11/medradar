"""EPO European Publication Server 到底能不能免费拿到数据。

只读。PR #29 里那份 1,000 行的 connector 声称：
  无 key、无注册、无登录；robots.txt 公布 sitemap index；每周 sitemap 是 gzip XML；
  每份的前页 document.html 带完整 INID 书目数据。

先验证这个声称，再决定要不要移植。不搬代码，只用 urllib 探路。
"""

import gzip
import re
import urllib.error
import urllib.request

UA = "MedRadar-device-intel/0.1 (research; contact via medradar.icu)"
SITEMAP_INDEX = "https://data.epo.org/publication-server/sitemap.xml"
ROBOTS_URL = "https://data.epo.org/robots.txt"


def get(url: str, timeout: int = 60) -> tuple[int | None, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300]
    except Exception as e:  # noqa: BLE001
        print(f"      {type(e).__name__}: {str(e)[:140]}")
        return None, b""


print("  === 1. robots.txt（它真的公布了 sitemap 吗）===")
status, body = get(ROBOTS_URL)
print(f"      status={status}  {len(body):,} 字节")
if status == 200:
    text = body.decode("utf-8", "replace")
    for line in text.splitlines():
        if "sitemap" in line.lower() or "disallow" in line.lower():
            print(f"      {line.strip()[:110]}")

print()
print("  === 2. sitemap index ===")
status, body = get(SITEMAP_INDEX)
print(f"      status={status}  {len(body):,} 字节  head={body[:80]!r}")
if status == 200 and len(body) > 100:
    text = body.decode("utf-8", "replace")
    locs = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", text)
    print(f"      条目数: {len(locs):,}")
    for loc in locs[:3]:
        print(f"        {loc[:110]}")
    if locs:
        print(f"      最后一个: {locs[-1][:110]}")

    print()
    print("  === 3. 抽一个周 sitemap ===")
    target = locs[-1] if locs else None
    if target:
        status2, body2 = get(target, timeout=90)
        print(f"      {target[:100]}")
        print(f"      status={status2}  {len(body2):,} 字节  头 2 字节={body2[:2]!r}")
        raw = body2
        if body2[:2] == b"\x1f\x8b":
            try:
                raw = gzip.decompress(body2)
                print(f"      gzip 解压后 {len(raw):,} 字节")
            except Exception as e:  # noqa: BLE001
                print(f"      gzip 解压失败: {e}")
        text2 = raw.decode("utf-8", "replace")
        urls = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", text2)
        print(f"      这一周公布数: {len(urls):,}")
        for u in urls[:3]:
            print(f"        {u[:110]}")

        print()
        print("  === 4. 抽一份前页，看 INID 书目数据 ===")
        if urls:
            status3, body3 = get(urls[0], timeout=90)
            print(f"      {urls[0][:100]}")
            print(f"      status={status3}  {len(body3):,} 字节")
            if status3 == 200:
                page = body3.decode("utf-8", "replace")
                print(f"      页面 {len(page):,} 字符")
                # INID (11)(21)(22)(43)(45)(51)(54)(57)(71)(72)
                for code, label in (("11", "公布号"), ("21", "申请号"), ("22", "申请日"),
                                    ("43", "公布日"), ("45", "授权日"), ("51", "IPC"),
                                    ("54", "标题"), ("71", "申请人"), ("72", "发明人"),
                                    ("57", "摘要")):
                    m = re.search(r"\(\s*" + code + r"\s*\)", page)
                    print(f"        ({code}) {label:<6} {'有' if m else '—'}")
                title = re.search(r"<title>(.*?)</title>", page, re.S)
                if title:
                    print(f"        <title> {title.group(1).strip()[:90]}")
