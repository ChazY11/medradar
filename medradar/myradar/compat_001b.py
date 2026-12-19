"""Compatibility mapping between MY-RADAR-001B browser prefs (legacy 17-event and current 31-canonical) and 001A profile."""
from __future__ import annotations
from typing import Any, Mapping
from .catalogs import Catalogs
from .profile import normalize_profile

CANON_EVENTS = {'new_product_launch','new_model','product_upgrade','product_discontinuation','fda_510k_clearance','fda_pma_approval','fda_de_novo','regulatory_change_other','product_recall','safety_alert','adverse_event_signal','patent_publication','patent_grant','new_technology_disclosure','paper_publication','clinical_trial_started','clinical_trial_results','clinical_trial_status_change','guideline_update','standard_update','acquisition','investment','partnership','financing','financial_report','organization_people_change','manufacturing_change','supply_chain_change','conference_market','regulatory_clearance_other','other'}
LEGACY_EVENT_TO_A = {'competitor_new_product':'new_product_launch','new_product_model':'new_model','regulatory_approval':'regulatory_clearance_other','recall':'product_recall','safety_warning':'safety_alert','adverse_signal':'adverse_event_signal','patent':'patent_publication','research_paper':'paper_publication','trial_result':'clinical_trial_results','technology_change':'new_technology_disclosure','performance_change':'product_upgrade','standards':'standard_update','merger':'acquisition','financing':'financing','strategic_partnership':'partnership','financial_news':'financial_report','other_news':'other'}
B_EVENT_TO_A = {**LEGACY_EVENT_TO_A, **{e:e for e in CANON_EVENTS}}
A_EVENT_TO_B = {e:e for e in CANON_EVENTS} | {'new_product_launch':'new_product_launch'}

LEGACY_COMPANY_TO_A = {'edwards':'edwards_lifesciences','fresenius':'fresenius_medical_care'}
A_COMPANY_TO_B_LEGACY = {v:k for k,v in LEGACY_COMPANY_TO_A.items()}
B_COMPANY_TO_A = {'mindray':'mindray','philips':'philips','ge_healthcare':'ge_healthcare','medtronic':'medtronic','boston_scientific':'boston_scientific','abbott':'abbott','dexcom':'dexcom','draeger':'draeger','edwards':'edwards_lifesciences','stryker':'stryker','siemens_healthineers':'siemens_healthineers','bd':'bd','baxter':'baxter','fresenius':'fresenius_medical_care','masimo':'masimo','terumo':'terumo','asahi_int_ecc':'asahi_int_ecc','microport':'microport','nihon_kohden':'nihon_kohden','venus_medtech':'venus_medtech','peijia':'peijia'}

LEGACY_DOMAIN_TO_A = {'patient_monitoring':['patient_monitoring'],'respiratory_anesthesia':['respiratory_support','anesthesia_equipment'],'neonatal':['neonatal_women'],'ecg_diagnostics':['ecg_diagnosis'],'ultrasound':['ultrasound_imaging'],'ivd':['ivd'],'cardiovascular':['cardiovascular_intervention'],'electrophysiology':['electrophysiology_ablation'],'surgical':['surgical_instruments'],'sensors':['medical_sensors'],'other_domain':['other']}
DIRECT_DOMAINS = {'medical_imaging','endoscopy_minimally_invasive','surgical_robotics','infusion_life_support','emergency_defibrillation','medical_software_ai','rehabilitation_home','materials_implants'}
B_DOMAIN_TO_A = dict(LEGACY_DOMAIN_TO_A) | {d:[d] for d in DIRECT_DOMAINS}
A_DOMAIN_TO_B = {}
for b, arr in LEGACY_DOMAIN_TO_A.items():
    for a in arr: A_DOMAIN_TO_B.setdefault(a, b)
for d in DIRECT_DOMAINS: A_DOMAIN_TO_B[d] = d
B_SUBTECH_TO_A = {'spo2':['signal_quality'],'ecg_monitoring':['signal_quality'],'nibp':['medical_sensors'],'ibp':['medical_sensors'],'etco2':['medical_sensors'],'alarms':['hmi'],'fusion':['control_algorithms'],'signal':['signal_quality'],'ventilator':['fluid_control'],'airway':[],'anesthesia':[],'pfa':['electrode_technology','energy_battery'],'catheter_electrode':['electrode_technology']}
B_PRIORITY_TO_A = {'must':'must_follow','high':'prioritize','normal':'normal','ignore':'not_interested'}
A_PRIORITY_TO_B = {'must_follow':'must','prioritize':'high','normal':'normal','not_interested':'ignore'}
B_ROLE_TO_A = {'platform_default':None,'custom':None,'rd_engineer':'systems_engineer','regulatory':'regulatory_affairs','rd_management':'rd_director','product_manager':'product_manager','hardware_engineer':'hardware_engineer','embedded_software_engineer':'embedded_software_engineer','algorithm_engineer':'algorithm_engineer','mechanical_engineer':'mechanical_engineer','materials_engineer':'materials_engineer','sensor_engineer':'sensor_engineer','test_validation_engineer':'test_validation_engineer','systems_engineer':'systems_engineer','production_process_engineer':'production_process_engineer','clinical_research':'clinical_research','regulatory_affairs':'regulatory_affairs','quality_manager':'quality_manager','tech_intelligence':'tech_intelligence','rd_director':'rd_director'}

def prefs_001b_to_profile(prefs: Mapping[str, Any], catalogs: Catalogs, *, profile_id: str = '001b-migration') -> tuple[dict[str, Any], list[str]]:
    """Convert 001B prefs (legacy or current canonical IDs) to a validated 001A profile."""
    warnings: list[str] = []
    if prefs.get('schema_version') not in (None, 1): warnings.append('unsupported 001b schema_version: '+str(prefs.get('schema_version')))
    companies = []
    for cid in prefs.get('selected_company_ids') or []:
        a = LEGACY_COMPANY_TO_A.get(cid, B_COMPANY_TO_A.get(cid, cid))
        if a in catalogs.by_company:
            if a not in companies: companies.append(a)
        else: warnings.append('unmapped company_id: '+str(cid))
    domains = []
    def add_domain(a):
        if a in catalogs.by_domain and a not in domains: domains.append(a)
    for did in prefs.get('selected_domains') or []:
        als = B_DOMAIN_TO_A.get(did, [])
        if not als: warnings.append('unmapped domain_id: '+str(did)); continue
        for a in als: add_domain(a)
    techs = []
    for tid in prefs.get('selected_technologies') or []:
        if tid in B_SUBTECH_TO_A:
            als = B_SUBTECH_TO_A[tid]
            if not als: warnings.append('001b technology has no 001a tech equivalent: '+str(tid)+' (kept as keyword)')
            for a in als:
                if a in catalogs.by_tech and a not in techs: techs.append(a)
            continue
        prefix = str(tid).split('__', 1)[0] if '__' in str(tid) else ''
        parent = B_DOMAIN_TO_A.get(prefix, [])
        if prefix in DIRECT_DOMAINS and parent:
            for a in parent: add_domain(a)
            warnings.append('001b subtech mapped to parent domain: '+str(tid)+' -> '+str(parent))
        else:
            warnings.append('unmapped technology_id (kept as keyword): '+str(tid))
            if tid not in (prefs.get('selected_keywords') or []): pass
    keywords = list(prefs.get('selected_keywords') or [])
    for tid in prefs.get('selected_technologies') or []:
        if tid not in B_SUBTECH_TO_A and not (('__' in str(tid)) and str(tid).split('__',1)[0] in DIRECT_DOMAINS):
            if tid not in keywords: keywords.append(str(tid))
    product_ids = []; selected_products = list(prefs.get('selected_products') or [])
    for prod in selected_products:
        key = str(prod).strip()
        if not key: continue
        if key in catalogs.by_product:
            if key not in product_ids: product_ids.append(key)
        elif key not in keywords: keywords.append(key); warnings.append('001b product kept as keyword: '+key)
    prefs_events = {}
    for et in prefs.get('selected_event_types') or []:
        a = B_EVENT_TO_A.get(et)
        if a: prefs_events[a] = 'prioritize'
        else: warnings.append('unmapped event_type: '+str(et))
    for et, lvl in (prefs.get('priority_rules') or {}).items():
        a = B_EVENT_TO_A.get(et); pa = B_PRIORITY_TO_A.get(str(lvl))
        if a and pa: prefs_events[a] = pa
        else: warnings.append('unmapped priority rule: '+str(et)+'='+str(lvl))
    raw_role = prefs.get('role_template'); role_id = B_ROLE_TO_A.get(raw_role) if raw_role else None
    if raw_role and raw_role not in B_ROLE_TO_A: warnings.append('unmapped role_template: '+str(raw_role))
    if role_id and role_id not in catalogs.by_role: role_id = None; warnings.append('role not in 001a catalog: '+str(raw_role))
    profile = normalize_profile({'profile_id': profile_id, 'personalization_enabled': True, 'strict_company': True, 'discovery_enabled': not bool(prefs.get('radar_discovery_disabled')), 'company_ids': companies, 'domain_ids': domains, 'technology_ids': techs, 'product_ids': product_ids, 'keywords': keywords, 'role_id': role_id, 'event_type_preferences': prefs_events, 'ignored_event_ids': list(prefs.get('ignored_event_ids') or [])}, catalogs)
    return profile, warnings

def profile_to_prefs_001b(profile: Mapping[str, Any], catalogs: Catalogs) -> tuple[dict[str, Any], list[str]]:
    """Convert 001A profile to 001B current prefs (canonical IDs); legacy aliases are used only for old IDs."""
    p = normalize_profile(profile, catalogs); warnings: list[str] = []
    comp = []
    for a in p['company_ids']:
        b = A_COMPANY_TO_B_LEGACY.get(a, a)
        if b not in comp: comp.append(b)
    doms = []
    for a in p['domain_ids']:
        b = A_DOMAIN_TO_B.get(a)
        if b and b not in doms: doms.append(b)
        elif not b: warnings.append('001a domain not in 001b catalog: '+a)
    techs = []
    for a in p['technology_ids']:
        hits = [b for b, arr in B_SUBTECH_TO_A.items() if a in arr]
        if not hits: warnings.append('001a technology not in 001b subtech catalog: '+a)
        for b in hits:
            if b not in techs: techs.append(b)
    event_types = []; rules = {}
    for a, pr in p['event_type_preferences'].items():
        b = A_EVENT_TO_B.get(a)
        if not b: warnings.append('001a event not in 001b catalog: '+a); continue
        if pr == 'not_interested': rules[b] = 'ignore'
        elif pr == 'normal': rules[b] = 'normal'
        elif pr in ('must_follow','prioritize'):
            rules[b] = A_PRIORITY_TO_B[pr]
            if b not in event_types: event_types.append(b)
    prefs = {'schema_version': 1, 'onboarded': True, 'selected_company_ids': comp, 'selected_products': list(p['product_ids']), 'selected_domains': doms, 'selected_technologies': techs, 'selected_keywords': list(p['keywords']), 'selected_event_types': event_types, 'priority_rules': rules, 'role_template': (p['role_id'] or 'platform_default'), 'default_view': 'all', 'sort_preference': 'relevance', 'updated_at': '', 'recent_company_ids': [], 'bookmarks': [], 'ignored_event_ids': list(p.get('ignored_event_ids') or []), 'radar_discovery_disabled': not p['discovery_enabled']}
    return prefs, warnings
