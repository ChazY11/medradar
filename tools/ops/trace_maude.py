#!/usr/bin/env python3
"""打印 maude 适配器真实请求的参数与结果，定位 400。"""
import sys

REL = "/srv/medradar/radar/releases/intel-v4-202611231850"
sys.path.insert(0, REL)

from medradar.radar import http as radar_http  # noqa: E402
from medradar.radar.adapters import maude as md  # noqa: E402
from medradar.radar.adapter import CollectContext  # noqa: E402
from medradar.radar.taxonomy import load_taxonomy  # noqa: E402

original = radar_http.PoliteFetcher.get_json


def traced(self, url, *, params=None, **kwargs):
    print(f"    GET {url}")
    print(f"      params={dict(params or {})}")
    try:
        data = original(self, url, params=params, **kwargs)
        rows = (data or {}).get("results") or []
        print(f"      OK · rows={len(rows)}")
        return data
    except Exception as error:
        print(f"      → {type(error).__name__}: {str(error)[:200]}")
        raise


radar_http.PoliteFetcher.get_json = traced
md.PoliteFetcher = radar_http.PoliteFetcher

taxonomy = load_taxonomy()
adapter = md.MaudeAdapter(taxonomy) if hasattr(md, "MaudeAdapter") else None
if adapter is None:
    for name in dir(md):
        if name.endswith("Adapter"):
            adapter = getattr(md, name)(taxonomy)
            print(f"  adapter: {name}")
            break

fetcher = radar_http.PoliteFetcher(max_requests=3)
ctx = CollectContext(fetcher=fetcher, ledger=None, watermark="2026-11-24T11:25:32+00:00")
scopes = adapter.plan(ctx)
print(f"  scopes: {[s.scope_id for s in scopes]}")
for scope in scopes:
    try:
        page = adapter.fetch_page(ctx, scope, None)
        print(f"    {scope.scope_id}: {len(page.records)} 条 · note={page.note}")
    except Exception as error:
        print(f"    {scope.scope_id}: 失败 {type(error).__name__}: {str(error)[:160]}")
