"""Bridge existing daily intelligence items into MY-RADAR standardized events."""
from __future__ import annotations
import re
from typing import Any, Mapping

def _infer_source_type(item: Mapping[str, Any]) -> str:
    src = str(item.get('source') or item.get('source_type') or '').lower()
    url = str(item.get('url') or item.get('source_url') or '').lower()
    if 'clinicaltrials' in src or 'clinicaltrials.gov' in url: return 'clinicaltrials'
    if 'fda' in src or 'fda.gov' in url: return 'fda'
    if src in ('sec','hkex','cninfo','pubmed','news','trial','clearance','filing'): return src
    if 'sec.gov' in url: return 'sec'
    if 'hkexnews' in url: return 'hkex'
    if 'cninfo' in url: return 'cninfo'
    if 'pubmed' in url or 'doi.org' in url: return 'pubmed'
    return src or 'other'

def daily_item_to_event(item: Mapping[str, Any]) -> dict[str, Any]:
    """Map a daily JSON item to the standardized MY-RADAR event input (lossless facts)."""
    ent = item.get('company') or item.get('entity') or item.get('entity_name') or ''
    entities = item.get('entities') if isinstance(item.get('entities'), list) else []
    company_names = []
    if isinstance(ent, str) and ent.strip(): company_names.append(ent.split('——')[0].strip())
    for e in entities:
        if isinstance(e, Mapping):
            n = e.get('name') or e.get('entity') or e.get('company')
            if n: company_names.append(str(n))
        elif isinstance(e, str): company_names.append(e)
    codes = item.get('product_codes')
    if codes is None:
        c = item.get('product_code') or item.get('device_product_code')
        codes = [c] if c else []
    if isinstance(codes, str): codes = re.split(r'[\s,;/]+', codes)
    sources = item.get('sources') if isinstance(item.get('sources'), list) else []
    first_url = ''
    if sources and isinstance(sources[0], Mapping): first_url = str(sources[0].get('url') or '')
    return {'event_id': item.get('event_id') or item.get('id') or item.get('id10'), 'title': item.get('title') or '', 'title_zh': item.get('title_zh') or item.get('title_cn') or '', 'summary': item.get('summary') or item.get('summary_zh') or '', 'summary_zh': item.get('summary_zh') or '', 'published_at': item.get('published_at') or item.get('published_raw') or item.get('event_date') or item.get('date'), 'first_seen_at': item.get('first_seen_at'), 'source_type': _infer_source_type(item), 'source_url': item.get('source_url') or item.get('url') or first_url, 'kind': item.get('kind') or item.get('event_type') or '', 'importance': item.get('importance'), 'company_names': company_names, 'company_roles': item.get('company_roles') if isinstance(item.get('company_roles'), Mapping) else {}, 'product_codes': [str(x) for x in (codes or []) if x], 'raw_text': item.get('raw_text') or item.get('description') or '', 'repeat_of': item.get('repeat_of'), 'source_kind': item.get('source_kind'), 'sources': sources, 'entity_context': item.get('entity_context'), 'product_code_context': item.get('product_code_context'), 'original_analysis': item.get('analysis'), 'original_unknown': item.get('unknown')}

def daily_items_to_events(items) -> list[dict[str, Any]]:
    return [daily_item_to_event(i) for i in items if isinstance(i, Mapping)]

def build_daily_feed(items, profile, catalogs, *, preclassified=None):
    from .engine import build_feed
    return build_feed(daily_items_to_events(items), profile, catalogs, preclassified=preclassified)
