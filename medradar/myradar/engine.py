"""MY-RADAR-001A engine: explainable classification, personal relevance, priority, discovery."""
from __future__ import annotations
import hashlib, re
from datetime import date, datetime
from typing import Any, Iterable, Mapping
from .catalogs import Catalogs, norm, _contains_term

PERSONAL_RELEVANCE_MIN = 15
RELEVANCE_WEIGHTS = {'company_direct': 45, 'company_related': 25, 'product': 35, 'domain_explicit': 15, 'domain_inferred': 5, 'tech_explicit': 10, 'tech_inferred': 4, 'keyword': 10, 'role_default': 5, 'event_must_follow': 20, 'event_prioritize': 15, 'priority_domain_or_company': 10}
PROVENANCE = ('explicit', 'inferred_from_product', 'inferred_from_company', 'low_confidence_candidate')
ACCEPTED_COMPANY_ROLES = {'applicant','manufacturer','regulatory_subject','patent_assignee','trial_sponsor','event_subject'}
BUSINESS_DOMAIN_HINTS = {
    'mindray': ['patient_monitoring','ultrasound_imaging'], 'philips': ['patient_monitoring','medical_imaging'],
    'ge_healthcare': ['medical_imaging','ultrasound_imaging','patient_monitoring'], 'draeger': ['respiratory_support','anesthesia_equipment'],
    'medtronic': ['cardiovascular_intervention','electrophysiology_ablation','patient_monitoring'], 'boston_scientific': ['electrophysiology_ablation','cardiovascular_intervention'],
    'abbott': ['cardiovascular_intervention'], 'johnson_johnson_medtech': ['surgical_instruments','electrophysiology_ablation'],
    'siemens_healthineers': ['medical_imaging'], 'masimo': ['patient_monitoring','medical_sensors'], 'nihon_kohden': ['patient_monitoring','ecg_diagnosis'],
    'edwards_lifesciences': ['cardiovascular_intervention'], 'stryker': ['surgical_instruments'], 'baxter': ['infusion_life_support'],
    'bd': ['infusion_life_support','ivd'], 'b_braun': ['surgical_instruments','infusion_life_support'], 'terumo': ['cardiovascular_intervention'],
    'olympus': ['endoscopy_minimally_invasive'], 'resmed': ['respiratory_support','rehabilitation_home'], 'hamilton_medical': ['respiratory_support'],
    'getinge': ['surgical_instruments'], 'fisher_paykel': ['respiratory_support'], 'intuitive_surgical': ['surgical_robotics'],
    'zimmer_biomet': ['materials_implants'], 'comen': ['patient_monitoring','neonatal_women'], 'covidien': ['surgical_instruments'],
}

def _text(event: Mapping[str, Any]) -> str:
    parts = [event.get('title'), event.get('title_zh'), event.get('title_cn'), event.get('summary'), event.get('summary_zh'), event.get('raw_text'), event.get('description')]
    return '\n'.join(str(x) for x in parts if x)

def _date(event: Mapping[str, Any]) -> str | None:
    raw = str(event.get('published_at') or event.get('published_raw') or event.get('event_date') or event.get('first_seen_at') or '')
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', raw)
    return m.group(0) if m else None

def _contains(text: str, term: str) -> bool:
    return _contains_term(text, str(term or ''))

def _company_alias_hit(text: str, alias: str) -> bool:
    a = str(alias or '')
    import re as _re
    if _re.search(r'[\u4e00-\u9fff]', a) and len(a) <= 3:
        # conservative CJK boundary: an alias inside a longer CJK company name is not a match (e.g. 强生 vs 九强生物)
        return bool(_re.search(r'(?<![\u4e00-\u9fff])' + _re.escape(a), text))
    return _contains_term(text, a)

def _source_type(event: Mapping[str, Any]) -> str:
    return str(event.get('source_type') or event.get('source') or event.get('kind') or '').lower()

def _event_type(text: str, event: Mapping[str, Any]) -> tuple[str, str, float]:
    t = text + ' ' + str(event.get('source_url') or event.get('url') or '')
    def rx(p): return re.search(p, t, re.I)
    kind = str(event.get('kind') or '').lower()
    src = _source_type(event)
    if rx(r'(\brecalls?\b|\brecalled\b|\brecalling\b|召回|field safety notice|\bFSN\b|early alert[^\n]*(removes|recall)|removes .* (bloodlines|catheter))'):
        return 'product_recall', 'recall/召回/early-alert removal wording', 0.88
    if rx(r'(safety alert|early alert|safety notice|安全警告|风险提示|national patient safety alert|\bdo not use\b[^\n]{0,120}\brisk\b|stop using affected|警告勿用)'):
        return 'safety_alert', 'safety alert / early alert wording', 0.82
    if rx(r'(\bPMA\b|premarket approval|PMA approval|approval order.*PMA)'):
        return 'fda_pma_approval', 'explicit PMA wording', 0.9
    if rx(r'(\bDe Novo\b|de novo classification|\bDEN\d{6}\b)'):
        return 'fda_de_novo', 'explicit De Novo wording', 0.9
    if rx(r'(510\s*\(?k\)?|\bK\d{6}\b|FDA clearance|cleared by FDA|FDA clears|clearance for)'):
        return 'fda_510k_clearance', 'explicit 510(k)/FDA clearance wording', 0.88
    if rx(r'(adverse event|\bMAUDE\b|\bMDR\b|malfunction|injury report|不良事件)'):
        return 'adverse_event_signal', 'adverse event/MDR/MAUDE wording', 0.78
    if rx(r'(patent (grant|granted)|granted patent|授权公告|专利授权)'):
        return 'patent_grant', 'explicit patent grant wording', 0.86
    if rx(r'(patent (application|publication)|published patent|专利公开|公开号)'):
        return 'patent_publication', 'explicit patent publication wording', 0.84
    if rx(r'((\\bFDA\\b.*\\b(approv|approves|approval|nod)\\b)|wins FDA approval|FDA nod)'):
        return 'regulatory_clearance_other', 'FDA approval/nod wording without 510(k)/PMA/De Novo detail', 0.68
    if rx(r'(guideline|指南|consensus statement|共识)'):
        return 'guideline_update', 'guideline wording', 0.86
    if rx(r'(\bIEC\b|\bISO\b|\bANSI\b|standard update|标准更新)'):
        return 'standard_update', 'standard wording', 0.84
    if rx(r'(raises?\s+\$|funding round|financing|series [A-E]|invests?\s+\$|investment)'):
        return 'financing', 'financing/investment wording', 0.84
    if rx(r'(clinical trial|\bNCT\d{8}\b|clinicaltrials|trial (results?|status|start)|primary endpoint|met endpoint|outcome)'):
        if rx(r'(primary endpoint met|met (the )?primary endpoint|met endpoint|\bresults?\b|topline|top-line|readout|达到主要终点|主要终点达到|试验结果|研究结果|结果)'):
            return 'clinical_trial_results', 'trial results/endpoint wording', 0.84
        if rx(r'(initiat|start|first patient|recruit|launch|启动|首例|招募)'):
            return 'clinical_trial_started', 'trial start/recruit wording', 0.8
        if src.startswith('clinicaltrials') or kind in ('trial','clinical'):
            return 'clinical_trial_status_change', 'trial registry record; not necessarily a new result', 0.62
        return 'clinical_trial_started', 'clinical trial wording', 0.65
    if rx(r'(\bacquir(?:e|es|ed|ing)\b|\bacquisition of\b|\bmerger\b|\btakeover\b|\bbuyout\b|\bbuy(?:s|ing)?\b|收购|并购|合并)'):
        return 'acquisition', 'acquisition/merger wording', 0.86
    if rx(r'(partnership|collaborat|license agreement|合作|授权协议)'):
        return 'partnership', 'partnership/licensing wording', 0.78
    if rx(r'(financing|funding round|series [A-E]|IPO|融资)'):
        return 'financing', 'financing wording', 0.82
    if rx(r'(financial results|revenue|earnings|annual report|10-K|8-K|财报|财务报告)'):
        return 'financial_report', 'financial report wording', 0.82
    if rx(r'(manufacturing|production (line|plant)|factory|plant|capacity|生产许可|工厂|产能)'):
        return 'manufacturing_change', 'manufacturing/production wording', 0.78
    if rx(r'(supply chain|shortage|supplier|raw material|供应链|短缺)'):
        return 'supply_chain_change', 'supply chain wording', 0.76
    if rx(r'(appoint|resign|chief executive|CEO|CFO|hiring|任命|高管变动)'):
        return 'organization_people_change', 'organization/people wording', 0.74
    if rx(r'(discontinu|停产|end of sale|end-of-life|\bEOL\b|withdraw from market)'):
        return 'product_discontinuation', 'discontinuation wording', 0.82
    if rx(r'(next[- ]generation|upgrade|software release|升级|新一代|version [0-9])'):
        return 'product_upgrade', 'upgrade/next-generation wording', 0.74
    if rx(r'(new (product|device|system)|launch(es|ed)?|introduc(es|ed)?|发布|推出|上市)'):
        return 'new_product_launch', 'launch/new product wording', 0.76
    if rx(r'(new model|new size|new configuration|型号|新款|新尺寸)'):
        return 'new_model', 'new model/size wording', 0.74
    if rx(r'(journal|pubmed|doi:|paper|study|research article|论文|研究)'):
        return 'paper_publication', 'paper/research wording', 0.78
    if rx(r'(conference|symposium|trade show|展会|学术会议)'):
        return 'conference_market', 'conference/market wording', 0.72
    if rx(r'(变更注册|延续注册|注册证变更|注册变更|延续注册证|注销注册|撤销注册)'):
        return 'regulatory_change_other', 'registration change/renewal wording', 0.74
    if rx(r'(取得.{0,20}注册证|获得.{0,20}注册证|获.{0,12}注册证|批准注册|注册证获批|医疗器械注册证|医疗器械注册证书|注册证书)'):
        return 'regulatory_clearance_other', 'NMPA/regional medical device registration approval wording', 0.76
    fallback = {'merger':'acquisition','licensing':'partnership','approval':'regulatory_change_other','clearance':'fda_510k_clearance','clinical':'paper_publication','trial':'clinical_trial_status_change','regulatory':'regulatory_change_other'}.get(kind)
    if fallback:
        return fallback, 'existing kind fallback: '+kind, 0.52
    return 'other', 'no specific event pattern matched', 0.35

def _evidence_quality(event: Mapping[str, Any]) -> dict[str, Any]:
    url = str(event.get('source_url') or event.get('url') or '').lower()
    official = any(x in url for x in ('fda.gov','clinicaltrials.gov','sec.gov','gov.uk','hkexnews','cninfo.com.cn','accessdata.fda.gov','doi.org','pubmed'))
    if official: return {'level':'high','reason':'official regulatory/clinical/registry or publisher source URL'}
    if url: return {'level':'medium','reason':'non-official URL; rely on original source check'}
    return {'level':'low','reason':'missing source URL'}

def _company_matches(text: str, event: Mapping[str, Any], cats: Catalogs) -> list[dict[str, Any]]:
    explicit = event.get('company_roles') if isinstance(event.get('company_roles'), Mapping) else {}
    _generic_entities = {'medtech', 'medical', 'healthcare', 'health', 'device', 'devices', 'pharma', 'biotech', 'tech', 'technology', 'company', 'group', 'news', 'source', 'unknown', 'other', 'inc', 'corp', 'ltd', 'llc', 'co'}
    structured = set()
    for key in ('company_names','companies','structured_company_names'):
        if isinstance(event.get(key), (list,tuple,set)): structured.update(str(x) for x in event[key])
    for key in ('entity','sponsor','applicant','manufacturer','assignee'):
        if event.get(key): structured.add(str(event[key]))
    title = str(event.get('title') or '') + ' ' + str(event.get('title_zh') or '')
    src = _source_type(event); src_url = str(event.get('source_url') or event.get('url') or '').lower()
    title_only_source = src.startswith(('pubmed','paper','clinicaltrials','clinical')) or 'pubmed' in src_url or 'clinicaltrials.gov' in src_url or 'doi.org' in src_url
    found = {}
    for alias, cid, _ in cats._company_aliases:
        in_struct = any(_company_alias_hit(x, alias) or (_company_alias_hit(alias, x) and norm(x) not in _generic_entities and len(norm(x)) >= 2) for x in structured if x)
        if not (_company_alias_hit(text, alias) or _company_alias_hit(title, alias) or in_struct):
            continue
        if True:
            in_title = _contains(title, alias)
            if cid in explicit: role = str(explicit[cid]); basis = 'explicit company_roles'; conf = 0.96
            elif in_struct:
                role = 'patent_assignee' if ('patent' in src or 'patent' in src_url) else ('trial_sponsor' if ('trial' in src or 'clinicaltrials' in src_url) else ('regulatory_subject' if any(k in src+src_url for k in ('fda','regulatory','recall','clearance')) else 'event_subject'))
                basis = 'structured field'; conf = 0.93
            elif in_title and title_only_source: role = 'mentioned_only'; basis = 'title mention in paper/trial source (not sponsor evidence)'; conf = 0.5
            elif in_title: role = 'event_subject'; basis = 'title subject mention (not structured; lower confidence)'; conf = 0.78
            else: role = 'mentioned_only'; basis = 'body mention only'; conf = 0.45
            match_type = 'direct' if role in ACCEPTED_COMPANY_ROLES else 'mentioned_only'
            candidate = {'canonical_company_id': cid, 'name_zh': cats.by_company[cid].get('name_zh'), 'name_en': cats.by_company[cid].get('name_en'), 'matched_alias': alias, 'role': role, 'match_type': match_type, 'confidence': conf, 'basis': basis}
            if cid not in found or conf > found[cid]['confidence']:
                found[cid] = candidate
    return sorted(found.values(), key=lambda x: -x['confidence'])

def _product_matches(text: str, cats: Catalogs) -> list[dict[str, Any]]:
    out = {}
    ambiguous = {'Root','root','Micra','Hugo','HARMONIC'}
    for p in cats.products:
        for alias in [p.get('name_en'), p.get('name_zh')] + list(p.get('aliases') or []):
            if not alias: continue
            if str(alias) in ambiguous:
                continue
            if _contains(text, alias):
                out[p['product_id']] = {'product_id': p['product_id'], 'name_zh': p.get('name_zh'), 'matched_alias': alias, 'provenance':'explicit', 'confidence':0.85}
                break
    return list(out.values())

def _find_domains(text: str, cats: Catalogs) -> tuple[list[str], list[dict[str, Any]], list[str], list[dict[str, Any]]]:
    explicit = {};
    for term, did, sid, kind in cats._domain_terms:
        if did == 'other': continue
        if _contains(text, term):
            explicit.setdefault(did, {'domain_id': did, 'label_zh': cats.by_domain[did].get('label_zh'), 'matched_term': term, 'subdomain_id': sid if sid != did else None, 'provenance':'explicit', 'confidence':0.82 if kind=='subdomain' else 0.76})
    return list(explicit), list(explicit.values()), [], []

def _find_techs(text: str, cats: Catalogs) -> tuple[list[str], list[dict[str, Any]]]:
    hits = {}
    for term, tid in cats._tech_terms:
        if _contains(text, term):
            hits.setdefault(tid, {'technology_id': tid, 'label_zh': cats.by_tech[tid].get('label_zh'), 'matched_term': term, 'provenance':'explicit', 'confidence':0.8})
    return list(hits), list(hits.values())

def _dedupe_key(event: Mapping[str, Any], text: str) -> str:
    eid = event.get('event_id') or event.get('id')
    if eid: return str(eid)
    return hashlib.sha1((norm(event.get('title'))+'|'+str(event.get('source_url') or event.get('url') or '')+'|'+str(_date(event) or '')).encode()).hexdigest()[:16]

def classify_event(event: Mapping[str, Any], cats: Catalogs) -> dict[str, Any]:
    text = _text(event); title = str(event.get('title') or '')
    company_matches = _company_matches(text, event, cats)
    product_matches = _product_matches(text, cats)
    domain_ids, domain_matches, _, _ = _find_domains(text, cats)
    tech_ids, tech_matches = _find_techs(text, cats)
    # Derived company-business domains are explicitly marked and never presented as source-explicit facts.
    inferred_domains = []
    for cm in company_matches:
        if cm['match_type'] == 'direct':
            for did in BUSINESS_DOMAIN_HINTS.get(cm['canonical_company_id'], []):
                if did not in domain_ids and did not in inferred_domains:
                    inferred_domains.append(did); domain_matches.append({'domain_id': did, 'label_zh': cats.by_domain[did].get('label_zh'), 'matched_term': cm.get('name_en'), 'subdomain_id': None, 'provenance':'inferred_from_company', 'confidence':0.35})
    all_domain_ids = domain_ids + inferred_domains
    et, et_evidence, et_conf = _event_type(text, event)
    product_ids = [p['product_id'] for p in product_matches]
    product_code_matches = cats.resolve_product_codes(event.get('product_codes') if event.get('product_codes') is not None else (event.get('product_code') if event.get('product_code') is not None else event.get('device_product_code')))
    explicit_conf = [m['confidence'] for m in domain_matches if m['provenance']=='explicit'] + [m['confidence'] for m in tech_matches] + [et_conf]
    comp_conf = 0.7 if not company_matches else max(m['confidence'] for m in company_matches)
    classification_confidence = round(min(0.99, sum(explicit_conf+[comp_conf])/max(1,len(explicit_conf)+1)), 3)
    facts = []
    imp = event.get('importance')
    try:
        imp = int(imp) if imp is not None and str(imp).strip() != '' else None
    except Exception:
        imp = None
    facts.append({'field':'title','value':title[:300],'source':'input title'})
    if event.get('source_url') or event.get('url'): facts.append({'field':'source_url','value':str(event.get('source_url') or event.get('url'))})
    if _date(event): facts.append({'field':'published_at','value':_date(event)})
    if isinstance(imp,int) and imp>0: facts.append({'field':'industry_importance_raw','value':imp})
    for cm in company_matches:
        if cm['match_type']=='direct': facts.append({'field':'company_match','value':cm['name_zh'] or cm['name_en'],'evidence':cm['matched_alias'],'role':cm['role']})
    unknowns = []
    if not event.get('source_url') and not event.get('url'): unknowns.append('缺少原始来源链接')
    if not _date(event): unknowns.append('缺少发布日期')
    if not company_matches: unknowns.append('未识别到结构化企业角色；不能将正文提及视为企业正式成果')
    elif all(m['match_type']=='mentioned_only' for m in company_matches): unknowns.append('企业仅被提及，缺少申请方/制造商/申办方等结构化角色证据')
    if event.get('original_unknown'): unknowns.append('原 daily 未披露：' + str(event.get('original_unknown')))
    return {'event_id': _dedupe_key(event, text), 'dedupe_key': _dedupe_key(event, text), 'title': event.get('title'), 'title_zh': event.get('title_zh') or event.get('title_cn'), 'summary': event.get('summary'), 'summary_zh': event.get('summary_zh'), 'raw_text': event.get('raw_text'), 'source_type': _source_type(event), 'source_url': event.get('source_url') or event.get('url') or '', 'published_at': _date(event), 'first_seen_at': event.get('first_seen_at'), 'company_ids': [m['canonical_company_id'] for m in company_matches if m['match_type']=='direct'], 'company_match_types': {m['canonical_company_id']: m['match_type'] for m in company_matches}, 'company_matches': company_matches, 'product_ids': product_ids, 'product_matches': product_matches, 'product_codes': [m['product_code'] for m in product_code_matches], 'product_family_ids': list(dict.fromkeys(m['family_id'] for m in product_code_matches if m.get('family_id'))), 'product_family_matches': product_code_matches, 'domain_ids': all_domain_ids, 'explicit_domain_ids': domain_ids, 'inferred_domain_ids': inferred_domains, 'domain_matches': domain_matches, 'technology_ids': tech_ids, 'technology_matches': tech_matches, 'event_type_ids': [et], 'event_type_confidence': et_conf, 'event_type_evidence': et_evidence, 'evidence_quality': _evidence_quality(event), 'classification_confidence': classification_confidence, 'classification_version': cats.version, 'repeat_of': event.get('repeat_of'), 'source_kind': event.get('source_kind'), 'sources': event.get('sources') or [], 'entity_context': event.get('entity_context'), 'product_code_context': event.get('product_code_context'), 'original_analysis': event.get('original_analysis'), 'original_unknown': event.get('original_unknown'), 'facts': facts, 'analysis': [{'type':'event_type','value':et,'evidence':et_evidence,'provenance':'explicit' if et_conf>=0.7 else 'low_confidence_candidate'}], 'unknowns': unknowns}

def _parse_day(value: str | None) -> date | None:
    if not value: return None
    try: return date.fromisoformat(str(value)[:10])
    except Exception: return None

def _relation_match(cid: str, watched: set[str], cats: Catalogs, event_day: str | None) -> tuple[str | None, str | None]:
    if cid in watched: return cid, 'direct'
    c = cats.by_company.get(cid) or {}
    parent = c.get('parent_company_id')
    if parent in watched:
        if event_day:
            ed = _parse_day(event_day)
            for rel in c.get('relations') or []:
                if rel.get('canonical_company_id') == parent or rel.get('type') == 'parent':
                    ef = _parse_day(rel.get('effective_from')); et = _parse_day(rel.get('effective_to'))
                    if ef and ed and ed < ef: return None, None
                    if et and ed and ed > et: return None, None
        elif any(r.get('effective_from') for r in (c.get('relations') or [])):
            return None, None
        return parent, 'subsidiary'
    # Parent watched child: look for a child whose parent is the watched company? handled by caller loop.
    return None, None

def _name(cats: Catalogs, cid: str) -> str:
    c = cats.by_company.get(cid) or {}
    return str(c.get('name_zh') or c.get('name_en') or cid)

def _label(cats: Catalogs, collection: dict[str, dict], key: str) -> str:
    item = collection.get(key) or {}
    return str(item.get('label_zh') or item.get('name_zh') or item.get('name_en') or key)

def personalize_event(classified: Mapping[str, Any], profile: Mapping[str, Any], cats: Catalogs) -> dict[str, Any]:
    out = dict(classified)
    profile = profile or {}
    ignored_ids = {str(x) for x in (profile.get('ignored_event_ids') or [])}
    ignored_event = str(out.get('event_id') or '') in ignored_ids
    raw_imp = None
    for f in classified.get('facts') or []:
        if f.get('field') == 'industry_importance_raw': raw_imp = f.get('value')
    out['industry_importance'] = {'score': raw_imp if isinstance(raw_imp, int) and raw_imp > 0 else None, 'source': 'existing_daily_importance' if isinstance(raw_imp, int) and raw_imp > 0 else 'unavailable', 'unchanged': True}
    rules: list[dict[str, Any]] = []
    reasons: list[str] = []
    discovery_reasons: list[str] = []
    filtered = ('用户已忽略该事件（ignored_event_ids）' if ignored_event else None)
    text = _text(classified)
    et = (classified.get('event_type_ids') or ['other'])[0]
    prefs = profile.get('event_type_preferences') or {}
    pref = prefs.get(et) if isinstance(prefs, Mapping) else None
    if pref == 'not_interested': filtered = '用户将事件类型“' + _label(cats, cats.by_event, et) + '”设置为不感兴趣'
    low = norm(text)
    for kw in profile.get('not_interested_keywords') or []:
        if norm(kw) and norm(kw) in low:
            filtered = '命中用户屏蔽关键词：' + str(kw); break
    watched = set(str(x) for x in (profile.get('company_ids') or []))
    direct_company_ids = {m['canonical_company_id'] for m in classified.get('company_matches', []) if m.get('match_type') == 'direct' and m.get('role') in ACCEPTED_COMPANY_ROLES}
    matched_watched: set[str] = set(); related_matches: list[dict[str, Any]] = []
    for cid in direct_company_ids:
        if cid in watched: matched_watched.add(cid)
    # If a watched company is the parent of a directly matched legal entity, expose the relation explicitly.
    if watched:
        for cid in list(direct_company_ids):
            rel_to, rel_type = _relation_match(cid, watched, cats, classified.get('published_at'))
            if rel_to and rel_type and cid not in watched:
                matched_watched.add(rel_to); related_matches.append({'watched_company_id': rel_to, 'related_company_id': cid, 'relation_type': rel_type, 'reason_zh': f'你关注了{_name(cats, rel_to)}，该事件涉及关联企业{_name(cats, cid)}（关系：{rel_type}，已按时间范围校验）。'})
    # optional reverse: event names parent while user watches subsidiary
    for w in watched:
        wc = cats.by_company.get(w) or {}
        for cid in direct_company_ids:
            if cid == wc.get('parent_company_id') and cid not in watched:
                if not any(x['watched_company_id']==w and x['related_company_id']==cid for x in related_matches):
                    matched_watched.add(w); related_matches.append({'watched_company_id': w, 'related_company_id': cid, 'relation_type': 'parent', 'reason_zh': f'你关注了{_name(cats, w)}，该事件涉及母公司{_name(cats, cid)}（关系：parent，已按时间范围校验）。'})
    strict_excluded = bool(watched and profile.get('strict_company', True) and not matched_watched)
    personal_exclusion_reason = '严格企业筛选：未命中关注企业（包括关联企业）或命中证据仅为提及' if strict_excluded else None
    score = 0
    def add(rule_id, rule_type, matched_value, weight, explanation):
        nonlocal score
        score += weight; rules.append({'rule_id':rule_id,'rule_type':rule_type,'matched_value':matched_value,'weight':weight,'explanation_zh':explanation});
    if not filtered:
        for w in sorted(matched_watched):
            if any(x.get('canonical_company_id') == w for x in classified.get('company_matches', [])):
                add('company:'+w, 'company_direct', w, RELEVANCE_WEIGHTS['company_direct'], f'你关注了{_name(cats, w)}，该事件直接命中该企业。')
                reasons.append(f'你关注了{_name(cats, w)}。')
        for rel in related_matches:
            add('company_related:'+rel['watched_company_id']+':'+rel['related_company_id'], 'company_related', rel['related_company_id'], RELEVANCE_WEIGHTS['company_related'], rel['reason_zh'])
            reasons.append(rel['reason_zh'])
        if not matched_watched and watched:
            for m in classified.get('company_matches', []):
                if m.get('canonical_company_id') in watched and m.get('match_type') == 'mentioned_only':
                    add('company_mentioned:'+m['canonical_company_id'], 'company_mentioned', m['canonical_company_id'], 5, f'{_name(cats, m["canonical_company_id"])}仅在标题/正文中被提及，不能当作该企业的正式研发成果。')
        # watched products
        for pm in classified.get('product_matches', []):
            if pm['product_id'] in set(profile.get('product_ids') or []):
                add('product:'+pm['product_id'], 'product', pm['product_id'], RELEVANCE_WEIGHTS['product'], f'你关注了产品{pm.get("name_zh") or pm["product_id"]}，原文出现“{pm.get("matched_alias")}”。')
                reasons.append(f'你关注了产品{pm.get("name_zh") or pm["product_id"]}。')
        # structured product-code families (reused product_families register)
        watched_families = set(profile.get('product_family_ids') or [])
        for fm in classified.get('product_family_matches', []):
            fid = fm.get('family_id')
            if fid and fid in watched_families:
                label = fm.get('family_name_zh') or fid
                add('product_family:'+fid, 'product_family', fid, RELEVANCE_WEIGHTS['product'], f'命中你关注的产品家族：{label}（结构化产品码 {fm.get("product_code")}）。')
                reasons.append(f'命中你关注的产品家族：{label}。')
        watched_domains = set(profile.get('domain_ids') or [])
        for dm in classified.get('domain_matches', []):
            did = dm.get('domain_id'); prov = dm.get('provenance')
            if did in watched_domains:
                if prov == 'explicit':
                    add('domain:'+did, 'domain_explicit', did, RELEVANCE_WEIGHTS['domain_explicit'], f'命中你关注的技术领域：{_label(cats, cats.by_domain, did)}（原文出现“{dm.get("matched_term")}”）。')
                    reasons.append(f'命中你关注的技术领域：{_label(cats, cats.by_domain, did)}。')
                elif prov == 'inferred_from_company':
                    add('domain_inferred:'+did, 'domain_inferred', did, RELEVANCE_WEIGHTS['domain_inferred'], f'根据已匹配企业主营业务推导领域：{_label(cats, cats.by_domain, did)}（系统推导，不是原文明确出现）。')
                    reasons.append(f'系统根据企业主营业务推导可能涉及{_label(cats, cats.by_domain, did)}，该标签不是原文事实。')
        watched_tech = set(profile.get('technology_ids') or [])
        for tm in classified.get('technology_matches', []):
            tid = tm.get('technology_id')
            if tid in watched_tech:
                add('technology:'+tid, 'technology', tid, RELEVANCE_WEIGHTS['tech_explicit'], f'命中你关注的技术方向：{_label(cats, cats.by_tech, tid)}（原文出现“{tm.get("matched_term")}”）。')
                reasons.append(f'命中你关注的技术方向：{_label(cats, cats.by_tech, tid)}。')
        for kw in profile.get('keywords') or []:
            if kw and norm(kw) in low:
                add('keyword:'+str(kw), 'keyword', kw, RELEVANCE_WEIGHTS['keyword'], f'命中你的关键词：{kw}。')
                reasons.append(f'原文命中你的关键词：{kw}。')
        role = cats.by_role.get(str(profile.get('role_id') or '')) or {}
        if role:
            rd = set(role.get('default_domains') or []); rt = set(role.get('default_technologies') or [])
            hit_rd = rd & set(classified.get('domain_ids') or [])
            hit_rt = rt & set(classified.get('technology_ids') or [])
            for did in sorted(hit_rd):
                if did in watched_domains:
                    continue
                add('role_domain:'+did, 'role_default', did, RELEVANCE_WEIGHTS['role_default'], f'你选择的岗位是{role.get("label_zh")}，岗位模板默认关注领域：{_label(cats, cats.by_domain, did)}。')
                reasons.append(f'岗位模板（{role.get("label_zh")}）默认关注{_label(cats, cats.by_domain, did)}。')
            for tid in sorted(hit_rt):
                if tid in watched_tech:
                    continue
                add('role_tech:'+tid, 'role_default', tid, RELEVANCE_WEIGHTS['role_default'], f'你选择的岗位是{role.get("label_zh")}，岗位模板默认关注技术方向：{_label(cats, cats.by_tech, tid)}。')
                reasons.append(f'岗位模板（{role.get("label_zh")}）默认关注{_label(cats, cats.by_tech, tid)}。')
        if pref in ('must_follow','prioritize'):
            w = RELEVANCE_WEIGHTS['event_must_follow'] if pref == 'must_follow' else RELEVANCE_WEIGHTS['event_prioritize']
            add('event_pref:'+et, 'event_preference', et, w, f'你将事件类型“{_label(cats, cats.by_event, et)}”设置为{pref}。')
            reasons.append(f'你将事件类型“{_label(cats, cats.by_event, et)}”设置为{pref}。')
    # priority precedence: explicit event must/not > explicit priority company/domain/tech > explicit event normal > role default > normal
    priority = 'normal'; priority_score = 2; priority_reason = '默认正常展示'
    if pref == 'must_follow': priority, priority_score, priority_reason = 'must_follow', 4, '用户明确将事件类型设为必须关注'
    elif pref == 'not_interested': priority, priority_score, priority_reason = 'not_interested', 0, '用户明确将事件类型设为不感兴趣'
    else:
        pri_companies = set(profile.get('priority_company_ids') or []); pri_domains = set(profile.get('priority_domain_ids') or []); pri_tech = set(profile.get('priority_technology_ids') or [])
        if (matched_watched & pri_companies) or (pri_domains & set(classified.get('domain_ids') or [])) or (pri_tech & set(classified.get('technology_ids') or [])):
            priority, priority_score, priority_reason = 'prioritize', 3, '命中用户明确设置的优先企业/领域/技术'
        elif pref == 'prioritize': priority, priority_score, priority_reason = 'prioritize', 3, '用户明确将事件类型设为优先展示'
        elif pref == 'normal': priority, priority_score, priority_reason = 'normal', 2, '用户明确将事件类型设为正常展示，不由岗位模板升级'
        else:
            role = cats.by_role.get(str(profile.get('role_id') or '')) or {}
            if et in set(role.get('priority_event_types') or []): priority, priority_score, priority_reason = 'prioritize', 3, f'岗位模板（{role.get("label_zh")}）默认优先此类事件'
    score = min(100, score)
    strong = any(r.get('rule_type') in {'company_direct','company_related','product','domain_explicit','technology','keyword','event_preference'} for r in rules)
    is_personal = bool(profile.get('personalization_enabled', True) and not filtered and not strict_excluded and strong and score >= PERSONAL_RELEVANCE_MIN and rules)
    # Discovery is separate and never uses strict-company matches; exclude any watched company match of any role.
    watched_company_in_event = any(m.get('canonical_company_id') in watched for m in classified.get('company_matches', []))
    discovery_score = 0; discovery_hits = []
    if profile.get('discovery_enabled', True) and not filtered and not is_personal and not watched_company_in_event:
        for dm in classified.get('domain_matches', []):
            if dm.get('domain_id') in set(profile.get('domain_ids') or []) and dm.get('provenance') == 'explicit':
                discovery_score += 15; discovery_hits.append(f'命中你关注的技术领域：{_label(cats, cats.by_domain, dm["domain_id"])}')
        for tm in classified.get('technology_matches', []):
            if tm.get('technology_id') in set(profile.get('technology_ids') or []):
                discovery_score += 10; discovery_hits.append(f'命中你关注的技术方向：{_label(cats, cats.by_tech, tm["technology_id"])}')
        for kw in profile.get('keywords') or []:
            if kw and norm(kw) in low: discovery_score += 10; discovery_hits.append(f'命中你的关键词：{kw}')
    is_discovery = bool(profile.get('discovery_enabled', True) and not filtered and not watched_company_in_event and discovery_score >= 10 and discovery_hits)
    if is_discovery:
        watched_set = watched
        if classified.get('company_ids'):
            unseen = [x for x in classified['company_ids'] if x not in watched_set]
            if unseen: discovery_reasons.append('未关注企业：' + '、'.join(_name(cats, x) for x in unseen) + '。')
            else: discovery_reasons.append('该事件未命中已关注企业。')
        else: discovery_reasons.append('未识别到已关注企业。')
        discovery_reasons.extend(discovery_hits)
        discovery_reasons.append('以上仅进入雷达发现候选，不进入严格企业关注列表。')
    if not is_personal and personal_exclusion_reason: filtered_out_reason = personal_exclusion_reason
    out.update({'personal_relevance': {'score': score, 'components': rules, 'minimum': PERSONAL_RELEVANCE_MIN, 'is_probability': False}, 'personal_priority': {'level': priority, 'rank': priority_score, 'reason': priority_reason}, 'matched_rules': rules, 'recommendation_reasons_zh': reasons if is_personal else [], 'discovery_reasons_zh': discovery_reasons if is_discovery else [], 'is_personal': is_personal, 'is_discovery': is_discovery, 'filtered_out_reason': filtered or personal_exclusion_reason, 'hard_filtered': bool(filtered), 'personal_excluded_reason': personal_exclusion_reason, 'personalization_version': 'my-radar-001a.v1'})
    return out

def dedupe_events(events: Iterable[Mapping[str, Any]]) -> tuple[list[Mapping[str, Any]], int]:
    seen = set(); out = []; dup = 0
    for e in events:
        key = e.get('event_id') or e.get('id')
        if not key:
            key = hashlib.sha1((norm(e.get('title'))+'|'+str(e.get('source_url') or e.get('url') or '')+'|'+str(_date(e) or '')).encode()).hexdigest()[:16]
        if key in seen: dup += 1; continue
        seen.add(key); out.append(e)
    return out, dup

def build_feed(events: Iterable[Mapping[str, Any]], profile: Mapping[str, Any] | None, cats: Catalogs, preclassified: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any]:
    profile = dict(profile or {})
    raw = list(events); unique, duplicates = dedupe_events(raw)
    if preclassified is not None:
        classified = [dict(preclassified[e.get('event_id') or e.get('id')]) if (e.get('event_id') or e.get('id')) in preclassified else classify_event(e, cats) for e in unique]
    else:
        classified = [classify_event(e, cats) for e in unique]
    personal = []; discovery = []; safety = []; excluded = []
    for c in classified:
        if not profile.get('personalization_enabled', True):
            personal_out = c
        else:
            personal_out = personalize_event(c, profile, cats)
        imp = (c.get('facts') or [])
        raw_imp = next((f.get('value') for f in imp if f.get('field')=='industry_importance_raw'), None)
        etype = (c.get('event_type_ids') or ['other'])[0]
        # Platform-wide safety alerts are independent of personal filters (including ignored_event_ids).
        if etype in ('product_recall','safety_alert','adverse_event_signal') and isinstance(raw_imp,int) and raw_imp >= 4:
            sc = dict(c); sc['global_safety'] = True; sc['global_safety_reason_zh'] = f'重大安全事件（事件类型 {etype}，原始行业重要性 {raw_imp}/5）；独立全局安全提示，不代表个人关注命中。'; safety.append(sc)
        if profile.get('personalization_enabled', True):
            if personal_out.get('hard_filtered'): excluded.append({'event_id':c['event_id'], 'reason':personal_out['filtered_out_reason']}); continue
            if personal_out.get('is_personal'): personal.append(personal_out)
            if personal_out.get('is_discovery'): discovery.append(personal_out)
            if not personal_out.get('is_personal') and not personal_out.get('is_discovery') and personal_out.get('personal_excluded_reason'): excluded.append({'event_id': c['event_id'], 'reason': personal_out['personal_excluded_reason']})
    def imp_of(x):
        return next((int(f.get('value') or 0) for f in (x.get('facts') or []) if f.get('field')=='industry_importance_raw' and isinstance(f.get('value'), int)), 0)
    personal.sort(key=lambda x: (-(x.get('personal_priority') or {}).get('rank',0), -(x.get('personal_relevance') or {}).get('score',0), -imp_of(x), str(x.get('published_at') or '')), reverse=False)
    personal.sort(key=lambda x: ((x.get('personal_priority') or {}).get('rank',0), (x.get('personal_relevance') or {}).get('score',0), imp_of(x), str(x.get('published_at') or '')), reverse=True)
    discovery.sort(key=lambda x: (-(x.get('personal_relevance') or {}).get('score',0), str(x.get('published_at') or '')), reverse=True)
    platform = sorted(classified, key=lambda x: (-imp_of(x), str(x.get('published_at') or '')), reverse=False)
    platform.sort(key=lambda x: (imp_of(x), str(x.get('published_at') or '')), reverse=True)
    return {'schema':'my-radar.feed.v1','mode':'personalized' if profile.get('personalization_enabled', True) else 'platform_default','personal':personal if profile.get('personalization_enabled', True) else [],'discovery':discovery if profile.get('personalization_enabled', True) else [],'safety_alerts':safety,'platform_feed':[] if profile.get('personalization_enabled', True) else platform,'excluded':excluded,'counts':{'input_rows':len(raw),'deduped_events':len(unique),'duplicates_removed':duplicates,'personal':len(personal) if profile.get('personalization_enabled',True) else 0,'discovery':len(discovery) if profile.get('personalization_enabled',True) else 0,'safety_alerts':len(safety),'excluded':len(excluded)},'classification_version':cats.version}

class PersonalizationEngine:
    def __init__(self, catalogs: Catalogs | None = None): self.catalogs = catalogs or Catalogs()
    def classify(self, event: Mapping[str, Any]) -> dict[str, Any]: return classify_event(event, self.catalogs)
    def personalize(self, event: Mapping[str, Any], profile: Mapping[str, Any]) -> dict[str, Any]: return personalize_event(self.classify(event), profile, self.catalogs)
    def feed(self, events: Iterable[Mapping[str, Any]], profile: Mapping[str, Any], preclassified: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any]: return build_feed(events, profile, self.catalogs, preclassified=preclassified)
