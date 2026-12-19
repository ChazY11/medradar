#!/usr/bin/env python3
"""Evaluate MY-RADAR on actual production daily JSON files (read-only export)."""
from __future__ import annotations
import argparse, json, re, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from medradar.myradar import PersonalizationEngine, classify_event, daily_item_to_event
from tools.my_radar_evaluate import SCENARIOS

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('directory'); ap.add_argument('--out', default='')
    args = ap.parse_args(); files = sorted(Path(args.directory).glob('*.json'))
    rows = []
    for f in files:
        d = json.loads(f.read_text(encoding='utf-8'))
        for it in d.get('items') or []:
            x = daily_item_to_event(it); x['_file_date'] = d.get('date') or f.stem; rows.append(x)
    e = PersonalizationEngine(); cache = {}
    for x in rows:
        k = x['event_id']
        if k not in cache: cache[k] = classify_event(x, e.catalogs)
    vals = list(cache.values())
    def rate(n): return round(n / len(vals), 4) if vals else 0
    result = {'files': len(files), 'dates': [f.stem for f in files], 'input_rows': len(rows), 'unique_events': len(vals), 'duplicates_removed': len(rows) - len(vals), 'duplicate_row_rate': round((len(rows)-len(vals))/len(rows), 4) if rows else 0, 'field_coverage_rows': {'company': sum(1 for r in rows if r.get('company_names')), 'product_code': sum(1 for r in rows if r.get('product_codes')), 'summary': sum(1 for r in rows if r.get('summary')), 'source_url': sum(1 for r in rows if r.get('source_url'))}, 'coverage_unique': {'company_direct': rate(sum(1 for c in vals if c['company_ids'])), 'company_any': rate(sum(1 for c in vals if c['company_match_types'])), 'domain_explicit': rate(sum(1 for c in vals if c['explicit_domain_ids'])), 'technology_explicit': rate(sum(1 for c in vals if c['technology_ids'])), 'product_family_resolved': rate(sum(1 for c in vals if c['product_family_ids'])), 'event_type_specific': rate(sum(1 for c in vals if c['event_type_ids'] != ['other'])), 'unclassified_event': rate(sum(1 for c in vals if c['event_type_ids'] == ['other']))}, 'event_type_counts_unique': dict(Counter(c['event_type_ids'][0] for c in vals)), 'scenarios': {}}
    for name, p in SCENARIOS.items():
        f = e.feed(rows, p, preclassified=cache); result['scenarios'][name] = {'counts': f['counts'], 'personal_titles_sample': [x.get('title','')[:110] for x in f['personal'][:5]], 'discovery_titles_sample': [x.get('title','')[:110] for x in f['discovery'][:3]]}
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out: Path(args.out).write_text(text + '\n', encoding='utf-8')
    print(text)
if __name__ == '__main__': main()
