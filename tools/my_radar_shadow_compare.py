#!/usr/bin/env python3
"""Shadow-compare shipped MY-RADAR-001B metadata/filter with 001A engine on production daily JSON."""
from __future__ import annotations
import argparse, json, os, sys, unicodedata, re
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from medradar.myradar import PersonalizationEngine, classify_event, daily_item_to_event, prefs_001b_to_profile

def _load_001b():
    try:
        from medradar.radar import my_radar as mr
        return mr
    except Exception:
        candidates = []
        if os.environ.get('MY_RADAR_001B_SRC'): candidates.append(Path(os.environ['MY_RADAR_001B_SRC']))
        candidates += [ROOT, ROOT.parent, Path(__file__).resolve().parents[2]]
        for cand in candidates:
            if (cand / 'shadow001b' / 'my_radar.py').exists():
                sys.path.insert(0, str(cand))
                from shadow001b import my_radar as mr
                return mr
        raise RuntimeError('001B source not found; set MY_RADAR_001B_SRC to a directory containing shadow001b/my_radar.py')

mr = _load_001b()

def _norm(x): return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', str(x or '')).lower()).strip()
def _hit(item, key, selected): return bool(set(item.get(key) or []) & set(selected or []))
def _search(item, terms):
    t = _norm(item.get('search_text',''))
    return any(_norm(x) and _norm(x) in t for x in terms or [])
def filter_001b(items, prefs):
    saved = bool(prefs.get('selected_company_ids') or prefs.get('selected_products') or prefs.get('selected_domains') or prefs.get('selected_technologies') or prefs.get('selected_keywords') or prefs.get('selected_event_types') or prefs.get('priority_rules'))
    out=[]
    for it in items:
        if not saved: out.append(it); continue
        if prefs.get('selected_company_ids') and not _hit(it,'company_ids',prefs['selected_company_ids']): continue
        ds = list(prefs.get('selected_domains') or []) + list(prefs.get('selected_technologies') or [])
        if ds and not (_hit(it,'domain_ids',prefs.get('selected_domains')) or _hit(it,'tech_ids',prefs.get('selected_technologies'))): continue
        kw = list(prefs.get('selected_keywords') or []) + list(prefs.get('selected_products') or [])
        if kw and not _search(it, kw): continue
        out.append(it)
    return out

SCEN = {
 'patient_monitor': {'schema_version':1,'selected_company_ids':['philips'],'selected_products':[],'selected_domains':['patient_monitoring'],'selected_technologies':['spo2'],'selected_keywords':['血氧'],'selected_event_types':['recall','regulatory_approval','competitor_new_product'],'priority_rules':{'recall':'must'},'role_template':'rd_engineer','radar_discovery_disabled':False},
 'anesthesia': {'schema_version':1,'selected_company_ids':['draeger','ge_healthcare','mindray'],'selected_products':[],'selected_domains':['respiratory_anesthesia'],'selected_technologies':['ventilator'],'selected_keywords':['麻醉','呼吸机'],'selected_event_types':['recall','safety_warning','regulatory_approval'],'priority_rules':{'recall':'must'},'role_template':'rd_engineer','radar_discovery_disabled':True},
}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('directory'); ap.add_argument('--out',default=''); args=ap.parse_args(); files=sorted(Path(args.directory).glob('*.json'))
    e=PersonalizationEngine(); raw=[]; payload_items=[]; cache={}
    for f in files:
        d=json.loads(f.read_text(encoding='utf-8')); its=d.get('items') or []
        shown=[{**it,'event_id':it.get('event_id') or f'item-{i}'} for i,it in enumerate(its)]
        pl=mr.build_payload(date=str(d.get('date') or f.stem), shown=shown, day_total=len(shown), visible_total=len(shown), only='', dates=[])
        for bi,it in zip(pl['items'], shown): payload_items.append(bi); raw.append(it)
        for it in shown:
            ev=daily_item_to_event(it)
            if ev['event_id'] not in cache: cache[ev['event_id']]=classify_event(ev,e.catalogs)
    vals=list(cache.values()); n=len(raw)
    def rate(k): return round(k/n,4) if n else 0
    raw_classes=[cache[daily_item_to_event(it)['event_id']] for it in raw]
    summary={'files':len(files),'items':n,'unique_events':len(vals),'oneb_metadata_coverage':{'company_any':rate(sum(1 for x in payload_items if x['company_ids'])),'company_curated':rate(sum(1 for x in payload_items if any(not str(c).startswith(('duns:','day:')) for c in x['company_ids']))),'domain_any':rate(sum(1 for x in payload_items if x['domain_ids'])),'tech_any':rate(sum(1 for x in payload_items if x['tech_ids'])),'event_types':dict(Counter(x['event_type'] for x in payload_items))},'onea_metadata_coverage':{'company_direct':rate(sum(1 for x in raw_classes if x['company_ids'])),'domain_explicit':rate(sum(1 for x in raw_classes if x['explicit_domain_ids'])),'tech_any':rate(sum(1 for x in raw_classes if x['technology_ids'])),'event_types':dict(Counter(x['event_type_ids'][0] for x in raw_classes))},'scenarios_all_days':{}}
    seen_b=set()
    for name,prefs in SCEN.items():
        b=[]
        for bi in payload_items:
            pass
        # 001B is a per-day filter: rebuild per day for fair comparison
        b=[]
        for f in files:
            d=json.loads(f.read_text(encoding='utf-8')); its=d.get('items') or []
            shown=[{**it,'event_id':it.get('event_id') or f'item-{i}'} for i,it in enumerate(its)]
            pl=mr.build_payload(date=str(d.get('date') or f.stem), shown=shown, day_total=len(shown), visible_total=len(shown), only='', dates=[])
            b.extend(filter_001b(pl['items'], prefs))
        prof,w=prefs_001b_to_profile(prefs,e.catalogs); feed=e.feed(raw, prof, preclassified=cache)
        summary['scenarios_all_days'][name]={'oneb_filtered_rows':len(b),'oneb_filtered_unique':len({x['id'] for x in b}),'onea_personal_unique':feed['counts']['personal'],'onea_discovery_unique':feed['counts']['discovery'],'compat_warnings':w}
    out=json.dumps(summary,ensure_ascii=False,indent=2); print(out)
    if args.out: Path(args.out).write_text(out+'\n',encoding='utf-8')
if __name__=='__main__': main()
