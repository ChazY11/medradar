from __future__ import annotations

import json

from medradar.radar import my_radar as mr


def _catalog():
    items = [
        {'company': '迈瑞医疗'}, {'company': 'Philips'}, {'company': 'GE HealthCare'},
        {'company': '美敦力'}, {'company': '波科'}, {'company': 'Farapulse, Inc.'},
    ]
    return mr.build_company_catalog(items)


def test_aliases_map_to_stable_company_ids():
    cat = mr.build_company_catalog([{'company': '迈瑞医疗'}, {'company': 'Philips'}, {'company': 'GE HealthCare'}, {'company': '美敦力'}, {'company': '波科'}])
    for query, expected in [('迈瑞', 'mindray'), ('Mindray', 'mindray'), ('飞利浦', 'philips'), ('Philips', 'philips'), ('GE', 'ge_healthcare'), ('美敦力', 'medtronic'), ('波科', 'boston_scientific'), ('Boston Scientific', 'boston_scientific')]:
        hits = [c['id'] for c in cat if query.lower() in (' '.join([c['zh'], c['en']] + c['aliases'])).lower()]
        assert expected in hits, (query, expected, hits)
    ids = mr.map_company_ids({'company': '迈瑞医疗'}, cat)
    assert ids == ['mindray']


def test_unmapped_subsidiary_is_not_merged():
    cat = mr.build_company_catalog([{'company': 'Farapulse, Inc.'}])
    ids = mr.map_company_ids({'company': 'Farapulse, Inc.', 'entity_name': ''}, cat)
    assert ids and ids[0].startswith('day:')
    assert 'boston_scientific' not in ids


def test_event_type_and_domains_are_natural_chinese_and_real():
    item = {'kind': 'other', 'title': 'Mindray launches new SpO2 sensor', 'summary': '迈瑞发布新型血氧传感器，提升低灌注测量', 'analysis': '涉及血氧监测技术', 'unknown': '', 'company': '迈瑞医疗', 'source': 'MedTech Dive'}
    etype, tags = mr.classify_event(item)
    assert etype in mr.EVENT_LABEL
    assert 'competitor_new_product' in tags
    dom, tech, labels = mr.match_domains(item)
    assert 'patient_monitoring' in dom and 'spo2' in tech
    assert any('血氧监测' in x for x in labels)
    recall = {'kind': 'regulatory', 'title': 'FDA announces recall', 'summary': '产品发生召回', 'analysis': '', 'unknown': ''}
    assert mr.classify_event(recall)[0] == 'recall'
    assert len(mr.EVENT_TYPES) == 17
    assert {t['label'] for t in mr.TEMPLATES} >= {'平台默认', '研发工程师', '注册法规', '产品经理', '研发管理', '完全自定义'}


def test_payload_counts_and_safe_json():
    shown = [{'event_id': 'a1', 'kind': 'other', 'title': 'Mindray launches new SpO2 sensor', 'summary': '迈瑞发布血氧传感器', 'analysis': '', 'unknown': '', 'company': '迈瑞医疗', 'importance': 5, 'published_raw': '2026-12-18', 'url': 'https://example.org/x', 'sources': [{'name': 'x', 'url': 'https://example.org/x'}]}]
    p = mr.build_payload(date='2026-12-19', shown=shown, day_total=51, visible_total=50, only='', dates=['2026-12-19', '2026-12-18'])
    assert p['day_total'] == 51 and p['visible_total'] == 50 and p['folded_total'] == 1
    assert len(p['items']) == 1 and p['items'][0]['id'] == 'a1'
    raw = mr.json_for_script(p)
    assert '</script>' not in raw.lower()
    assert json.loads(raw)['items'][0]['company_ids'] == ['mindray']
    note = mr.scope_note(51, 50)
    assert '51' in note and '50' in note and '1' in note and '8-K' in note
    root = mr.render_root('2026-12-19', p)
    assert 'id="my-radar-root"' in root and 'id="my-radar-data"' in root and '.mr-sheet{' in root


def test_assets_cover_persistence_privacy_and_controls():
    js = mr.SCRIPT
    for token in ['medradar.myradar.v1', 'schema_version', 'localStorage', 'selected_company_ids', 'selected_technologies', 'priority_rules', 'role_template', 'default_view', 'sort_preference', 'updated_at', '设置保存在当前浏览器', '不感兴趣', '雷达发现', '为什么', '必须关注', '优先展示', '恢复默认', '取消修改', '保存为我的关注', '清除本次筛选', '重置全部偏好']:
        assert token in js, token
    assert 'selected_domains' in js and 'selected_keywords' in js and 'selected_event_types' in js



def test_templates_include_required_labels():
    labels = {t['label'] for t in mr.TEMPLATES}
    assert labels == {'平台默认', '研发工程师', '注册法规', '产品经理', '研发管理', '完全自定义'}


def test_extended_company_catalog_from_001a():
    ids = [c['id'] for c in mr.COMPANY_CATALOG]
    assert len(ids) == len(set(ids)) and len(ids) >= 100
    assert len(mr.COMPANY_CATALOG) == 21 + len(mr.EXTRA_COMPANY_CATALOG)
    # existing 001B IDs stay stable
    for cid in ('mindray','philips','ge_healthcare','medtronic','boston_scientific','abbott','dexcom','draeger','edwards','stryker','siemens_healthineers','bd','baxter','fresenius','masimo','terumo','asahi_int_ecc','microport','nihon_kohden','venus_medtech','peijia'):
        assert cid in ids
    cat = mr.build_company_catalog([{'company':'九强生物（300406）'}])
    assert mr.map_company_ids({'company':'九强生物（300406）'}, cat) == ['jiuqiang_biotech']
    assert mr.map_company_ids({'company':'江苏微创手术器械有限公司'}, cat) == []
    assert mr.map_company_ids({'company':'United Imaging Healthcare'}, mr.build_company_catalog([])) == ['united_imaging']
    assert '强生' not in [a for c in mr.EXTRA_COMPANY_CATALOG for a in c['aliases']]
    assert '微创' not in [a for c in mr.EXTRA_COMPANY_CATALOG for a in c['aliases']]


def test_extended_technology_domains_from_001a():
    ids = [d['id'] for d in mr.TECH_DOMAINS]
    assert len(ids) == len(set(ids)) and len(ids) >= 19
    for did in ('medical_imaging','endoscopy_minimally_invasive','surgical_robotics','infusion_life_support','emergency_defibrillation','medical_software_ai','rehabilitation_home','materials_implants'):
        assert did in ids
    d, tech, labels = mr.match_domains({'title':'Surgical robot platform with AI imaging','summary':'手术机器人辅助手术与影像导航'})
    assert 'surgical_robotics' in d
    d2, _, _ = mr.match_domains({'title':'Infusion pump and enteral feeding system','summary':'输注泵 肠内营养'})
    assert 'infusion_life_support' in d2
    all_kw = [k for dom in mr.EXTRA_TECH_DOMAINS for k in dom['keywords']]
    assert 'us' not in [k.lower() for k in all_kw]
    assert len(mr.EVENT_TYPES) == 17


def test_trial_registry_records_are_not_mislabelled_as_results():
    base = {'kind':'clinical','title':'Comparison of Monitoring Systems During Sleep','summary':'study protocol, no outcome reported'}
    et, tags = mr.classify_event(base)
    assert et != 'trial_result' and 'trial_result' not in tags
    et2, tags2 = mr.classify_event({'kind':'trial','title':'A Study of X in Adults','summary':'enrollment changes'})
    assert et2 == 'other_news' and 'trial_result' not in tags2
    et3, tags3 = mr.classify_event({'kind':'clinical','title':'Trial results: primary endpoint met','summary':'Results show reduction'})
    assert et3 == 'trial_result' and 'trial_result' in tags3
    et4, _ = mr.classify_event({'kind':'trial','title':'Two-year follow-up results of device study','summary':''})
    assert et4 == 'trial_result'


def test_clinical_record_not_hijacked_by_generic_tech_words():
    it = {'kind':'clinical','title':'A Randomized Study of Device X','summary':'研究涉及技术设计、算法优化与材料改进','analysis':'','unknown':''}
    et, tags = mr.classify_event(it)
    assert et == 'other_news' and 'trial_result' not in tags
    assert 'technology_change' in tags
    res = {'kind':'clinical','title':'Study X results','summary':'Results: primary endpoint met; 技术改进'}
    et2, tags2 = mr.classify_event(res)
    assert et2 == 'trial_result'
    recall = {'kind':'clinical','title':'Study device recall','summary':'产品召回'}
    assert mr.classify_event(recall)[0] == 'recall'
