#!/usr/bin/env python3
"""审计：线上被标记为 derived 的格子，逐条打印，确认它们都是「关于自己的测量」而不是主张。"""
import html
import re
import urllib.request

PAGES = ("/ops", "/sources", "/preprints")


def fetch(path: str) -> str:
    request = urllib.request.Request(f"http://127.0.0.1:8791{path}")
    request.add_header("X-Medradar-Selfcheck", "1")
    with urllib.request.urlopen(request, timeout=180) as response:
        return response.read().decode("utf-8", "replace")


total = 0
for path in PAGES:
    html_text = fetch(path)
    cells = re.findall(r'<([a-zA-Z]+)[^>]*data-census="derived"[^>]*>(.*?)</\1>', html_text, re.S)
    print(f"\n  {path}: {len(cells)} 个标记格")
    seen = set()
    for tag, inner in cells:
        text = html.unescape(re.sub(r"<[^>]+>", " ", inner))
        text = " ".join(text.split())
        key = (tag, text[:40])
        if key in seen:
            continue
        seen.add(key)
        total += 1
        print(f"    <{tag}> {text[:90]}")
print(f"\n  去重后共 {total} 个不同标记格")
