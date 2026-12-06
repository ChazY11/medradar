#!/usr/bin/env python3
"""追踪 openalex 适配器真实请求的 URL 与结果。"""
import sys

REL = "/srv/medradar/radar/releases/intel-v4-202611231850"
sys.path.insert(0, REL)

from medradar.radar import http as radar_http  # noqa: E402
from medradar.radar.adapters import openalex as oa  # noqa: E402

original = radar_http.PoliteFetcher.get_json


def traced(self, url, *, params=None, **kwargs):
    print(f"    GET {url}")
    print(f"      params={dict(params or {})}")
    try:
        return original(self, url, params=params, **kwargs)
    except Exception as error:
        print(f"      → {type(error).__name__}: {str(error)[:220]}")
        raise


radar_http.PoliteFetcher.get_json = traced
oa.PoliteFetcher = radar_http.PoliteFetcher

from medradar.radar.taxonomy import load_taxonomy  # noqa: E402
from medradar.radar.adapter import CollectContext  # noqa: E402

taxonomy = load_taxonomy()
fetcher = radar_http.PoliteFetcher(max_requests=4)
adapter = oa.OpenAlexAdapter(taxonomy, queries=oa.QUERIES)
ctx = CollectContext(fetcher=fetcher, ledger=None)
scopes = adapter.plan(ctx)[:1]
print(f"  scope: {[s.scope_id for s in scopes]}")
for scope in scopes:
    try:
        page = adapter.fetch_page(ctx, scope, None)
        print(f"    {scope.scope_id}: {len(page.records)} 条记录")
    except Exception as error:
        print(f"    {scope.scope_id}: 失败 {type(error).__name__}: {str(error)[:200]}")
