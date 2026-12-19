#!/usr/bin/env python3
"""Evaluate MY-RADAR explainable classification/personalization on exported daily rows."""
from __future__ import annotations
import argparse, json, re, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from medradar.myradar import PersonalizationEngine, classify_event

KIND_MAP = {'监管变化':'regulatory','器械清关':'clearance','其他':'other','临床试验':'trial','临床与科研':'clinical','并购与交易':'merger','审批与批准':'approval'}
def clean_entity(v):
    s = str(v or '').split('——')[0].strip()
    if not s or s.startswith('DUNS') or s.startswith('同上'): return ''
    return s
def normalize(row):
    url = row.get('source_url') or row.get('url') or ''
    ent = clean_entity(row.get('entity'))
    return {'event_id': row.get('id10') or row.get('event_id') or row.get('id'), 'title': row.get('title') or '', 'summary': row.get('summary') or row.get('summary_zh') or '', 'title_zh': row.get('title_zh') or '', 'published_at': row.get('date') or row.get('published_at'), 'source_url': url, 'source_type': 'news' if 'medtechdive' in url else ('fda' if 'fda.gov' in url else ('clinicaltrials' if 'clinicaltrials.gov' in url else ('sec' if 'sec.gov' in url else ('hkex' if 'hkexnews' in url else ('cninfo' if 'cninfo' in url else 'other'))))), 'kind': KIND_MAP.get(str(row.get('kind') or ''), str(row.get('kind') or '').lower()), 'importance': row.get('importance'), 'company_names': [ent] if ent else [], 'entity': ent, 'sponsor': row.get('sponsor') or ''}
SCENARIOS = {
 's1_patient_monitoring_algorithm': {'personalization_enabled':True,'strict_company':False,'company_ids':['mindray','philips','masimo'],'domain_ids':['patient_monitoring','medical_sensors'],'technology_ids':['medical_sensors','dsp','signal_quality'],'keywords':['PPG','血氧','SpO2','低灌注','运动干扰'],'role_id':'algorithm_engineer','discovery_enabled':True},
 's2_anesthesia_mechanical': {'personalization_enabled':True,'strict_company':False,'company_ids':['draeger','ge_healthcare','mindray'],'domain_ids':['anesthesia_equipment','respiratory_support'],'technology_ids':['fluid_control','mechanical_structure','medical_sensors'],'keywords':['气路','阀门','流量传感器','蒸发器','vaporizer'],'role_id':'mechanical_engineer','discovery_enabled':True},
 's3_ep_catheter': {'personalization_enabled':True,'strict_company':False,'company_ids':['boston_scientific','medtronic','abbott'],'domain_ids':['electrophysiology_ablation'],'technology_ids':['electrode_technology','materials_coatings','control_algorithms','energy_battery'],'keywords':['PFA','脉冲电场','导管','电极','绝缘','能量控制'],'role_id':'hardware_engineer','discovery_enabled':True},
 's4_regulatory': {'personalization_enabled':True,'strict_company':False,'company_ids':[],'domain_ids':[],'technology_ids':[],'keywords':[],'role_id':'regulatory_affairs','event_type_preferences':{'fda_510k_clearance':'prioritize','fda_pma_approval':'must_follow','fda_de_novo':'prioritize','product_recall':'must_follow','safety_alert':'must_follow','guideline_update':'prioritize','standard_update':'prioritize','regulatory_change_other':'prioritize'},'discovery_enabled':True},
 's5_rd_director': {'personalization_enabled':True,'strict_company':False,'company_ids':['mindray','philips','ge_healthcare','medtronic','boston_scientific','abbott'],'domain_ids':['patient_monitoring','ultrasound_imaging','cardiovascular_intervention'],'technology_ids':['artificial_intelligence','medical_sensors'],'keywords':[],'role_id':'rd_director','event_type_preferences':{'new_product_launch':'prioritize','acquisition':'must_follow','fda_pma_approval':'must_follow','fda_510k_clearance':'prioritize','new_technology_disclosure':'prioritize'},'discovery_enabled':True},
 's6_single_company_philips': {'personalization_enabled':True,'strict_company':True,'company_ids':['philips'],'domain_ids':[],'technology_ids':[],'keywords':[],'role_id':'systems_engineer','discovery_enabled':False},
 's7_technology_only': {'personalization_enabled':True,'strict_company':False,'company_ids':[],'domain_ids':['patient_monitoring','medical_sensors'],'technology_ids':['medical_sensors','dsp','signal_quality'],'keywords':['PPG','血氧','SpO2','低灌注','运动干扰'],'role_id':'sensor_engineer','discovery_enabled':True},
 's8_zero_result_strict': {'personalization_enabled':True,'strict_company':True,'company_ids':['hamilton_medical'],'domain_ids':['surgical_robotics'],'technology_ids':[],'keywords':[],'role_id':'systems_engineer','discovery_enabled':False},
}
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('input'); ap.add_argument('--out', default='')
    args = ap.parse_args(); rows = json.loads(Path(args.input).read_text(encoding='utf-8'))
    events = [normalize(r) for r in rows]; e = PersonalizationEngine()
    cache = {}
    for ev in events:
        if ev.get('event_id') not in cache: cache[ev['event_id']] = classify_event(ev, e.catalogs)
    classified = list(cache.values()); uniq, dup = {}, 0
    for c in classified:
        if c['event_id'] in uniq: dup += 1
        else: uniq[c['event_id']] = c
    vals = list(uniq.values())
    def rate(n): return round(n/len(vals),4) if vals else 0
    result = {'input_rows': len(rows), 'unique_events': len(vals), 'duplicates_removed': dup, 'duplicate_row_rate': round(dup/len(rows),4) if rows else 0, 'importance_distribution_rows': dict(Counter(int(r.get('importance') or 0) for r in rows)), 'chinese_summary_rows': sum(1 for r in rows if re.search(r'[\u4e00-\u9fff]', str(r.get('summary') or ''))), 'chinese_title_rows': sum(1 for r in rows if re.search(r'[\u4e00-\u9fff]', str(r.get('title') or ''))), 'coverage_unique': {'company_direct': rate(sum(1 for c in vals if c['company_ids'])), 'company_any_match': rate(sum(1 for c in vals if c['company_match_types'])), 'domain_explicit': rate(sum(1 for c in vals if c['explicit_domain_ids'])), 'domain_any': rate(sum(1 for c in vals if c['domain_ids'])), 'technology_explicit': rate(sum(1 for c in vals if c['technology_ids'])), 'event_type_specific': rate(sum(1 for c in vals if c['event_type_ids'] != ['other'])), 'unclassified_event': rate(sum(1 for c in vals if c['event_type_ids']==['other'])), 'product_explicit': rate(sum(1 for c in vals if c['product_ids']))}, 'event_type_counts_unique': dict(Counter(c['event_type_ids'][0] for c in vals)), 'scenarios': {}}
    for name, p in SCENARIOS.items():
        f = e.feed(events, p, preclassified=cache); result['scenarios'][name] = {'counts': f['counts'], 'personal_titles_sample': [x.get('title','')[:110] for x in f['personal'][:5]], 'personal_company_ids': sorted({cid for x in f['personal'] for cid in x.get('company_ids',[])})[:20], 'discovery_titles_sample': [x.get('title','')[:110] for x in f['discovery'][:3]]}
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out: Path(args.out).write_text(text+'\n', encoding='utf-8')
    print(text)
if __name__ == '__main__': main()
