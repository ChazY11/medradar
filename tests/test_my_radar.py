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
    assert 'new_product_launch' in tags
    dom, tech, labels = mr.match_domains(item)
    assert 'patient_monitoring' in dom and 'spo2' in tech
    assert any('血氧监测' in x for x in labels)
    recall = {'kind': 'regulatory', 'title': 'FDA announces recall', 'summary': '产品发生召回', 'analysis': '', 'unknown': ''}
    assert mr.classify_event(recall)[0] == 'product_recall'
    assert len(mr.EVENT_TYPES) == 31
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
    assert labels >= {'平台默认', '研发工程师', '注册法规', '产品经理', '研发管理', '完全自定义'}


def test_extended_company_catalog_from_001a():
    ids = [c['id'] for c in mr.COMPANY_CATALOG]
    assert len(ids) == len(set(ids)) and len(ids) >= 100
    # PHASE II (2026-12-23): the catalog also picks up companies from the shared entity registry
    # (科曼, 开立, 联影 …) that are not in the 001A extra list, so it is a superset now.
    assert len(mr.COMPANY_CATALOG) >= 21 + len(mr.EXTRA_COMPANY_CATALOG)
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
    assert len(mr.EVENT_TYPES) == 31


def test_canonical_001a_events_templates_and_legacy_map():
    ids = {e['id'] for e in mr.EVENT_TYPES}
    assert len(ids) == 31
    assert {'fda_510k_clearance', 'fda_pma_approval', 'fda_de_novo', 'product_recall', 'safety_alert',
            'adverse_event_signal', 'patent_publication', 'patent_grant', 'paper_publication',
            'clinical_trial_started', 'clinical_trial_results', 'clinical_trial_status_change',
            'guideline_update', 'standard_update', 'acquisition', 'investment', 'financing',
            'partnership', 'financial_report', 'organization_people_change', 'manufacturing_change',
            'supply_chain_change', 'conference_market', 'new_technology_disclosure'} <= ids
    labels = {t['label'] for t in mr.TEMPLATES}
    assert {'平台默认', '研发工程师', '注册法规', '产品经理', '研发管理', '完全自定义'} <= labels
    assert {'硬件研发工程师', '算法工程师', '临床研究人员', '注册法规工程师', '研发总监'} <= labels
    assert len(mr.TEMPLATES) == 20
    for role in mr.TEMPLATES:
        assert set(role['rules']) <= ids, role['id']
    for old, new in mr.LEGACY_EVENT_MAP.items():
        assert new in ids, (old, new)
    def cls(title, kind='other'):
        return mr.classify_event({'kind': kind, 'title': title, 'summary': '', 'analysis': '', 'unknown': '', 'source': ''})[0]
    assert cls('FDA 510(k) clearance for monitor', 'clearance') == 'fda_510k_clearance'
    assert cls('FDA grants PMA approval') == 'fda_pma_approval'
    assert cls('Company announces acquisition of startup') == 'acquisition'
    assert cls('New patent granted for catheter electrode') == 'patent_grant'
    assert cls('Mindray launches new SpO2 sensor') == 'new_product_launch'
    assert 'legacy_event_map' in mr.build_payload(date='2026-12-19', shown=[], day_total=0, visible_total=0, only='', dates=[])


def test_trial_registry_records_not_mislabelled_in_001a_taxonomy():
    reg = {'kind': 'trial', 'title': 'A Study of X in Adults', 'summary': 'enrollment changes', 'analysis': '', 'unknown': '', 'source': 'ClinicalTrials.gov'}
    et, tags = mr.classify_event(reg)
    assert et == 'clinical_trial_started' and 'clinical_trial_results' not in tags
    obs = {'kind': 'clinical', 'title': 'Comparison of Monitoring Systems During Sleep', 'summary': 'study protocol, no outcome reported', 'analysis': '', 'unknown': '', 'source': ''}
    et2, tags2 = mr.classify_event(obs)
    assert et2 != 'clinical_trial_results' and 'clinical_trial_results' not in tags2
    res = {'kind': 'clinical', 'title': 'Trial results: primary endpoint met', 'summary': 'Results show reduction', 'analysis': '', 'unknown': '', 'source': ''}
    et3, tags3 = mr.classify_event(res)
    assert et3 == 'clinical_trial_results' and 'clinical_trial_results' in tags3
    follow = {'kind': 'trial', 'title': 'Two-year follow-up results of device study', 'summary': '', 'analysis': '', 'unknown': '', 'source': ''}
    assert mr.classify_event(follow)[0] == 'clinical_trial_results'


def test_clinical_record_not_hijacked_by_generic_tech_words():
    it = {'kind': 'clinical', 'title': 'A Randomized Study of Device X', 'summary': '研究涉及技术设计、算法优化与材料改进', 'analysis': '', 'unknown': '', 'source': ''}
    et, tags = mr.classify_event(it)
    assert et not in ('new_technology_disclosure', 'new_product_launch', 'clinical_trial_results')
    assert 'clinical_trial_results' not in tags
    assert 'new_technology_disclosure' in tags
    res = {'kind': 'clinical', 'title': 'Study X results', 'summary': 'Results: primary endpoint met; 技术改进', 'analysis': '', 'unknown': '', 'source': ''}
    assert mr.classify_event(res)[0] == 'clinical_trial_results'
    recall = {'kind': 'clinical', 'title': 'Study device recall', 'summary': '产品召回', 'analysis': '', 'unknown': '', 'source': ''}
    assert mr.classify_event(recall)[0] == 'product_recall'


def test_paused_trial_status_change_wins_over_started():
    et, tags = mr.classify_event({'kind':'trial','title':'Study paused after adverse event','summary':'study paused','source':''})
    assert et == 'clinical_trial_status_change'
    assert 'clinical_trial_status_change' in tags
    et2, tags2 = mr.classify_event({'kind':'trial','title':'A Study of Device X','summary':'enrollment ongoing','source':''})
    assert et2 == 'clinical_trial_started'


def test_company_follow_on_detail_page():
    assert mr.company_id_for('Philips Medical Systems Nederland B.V.') == 'philips'
    assert mr.company_id_for('Shenzhen Mindray Bio-Medical Electronics Co., Ltd.') == 'mindray'
    assert mr.company_id_for('Some Unknown Legal Entity', '999999999') == 'duns:999999999'
    assert mr.company_id_for('Some Unknown Legal Entity').startswith('day:')
    html = mr.company_follow_html('Philips Medical Systems Nederland B.V.', '413819707')
    assert 'data-mr-follow="philips"' in html and '关注企业' in html and '/daily' in html and '暂不跨设备同步' in html
    assert 'selected_company_ids' in mr.COMPANY_FOLLOW_SCRIPT and 'medradar.myradar.v1' in mr.COMPANY_FOLLOW_SCRIPT


def test_product_follow_uses_stable_001a_product_ids():
    assert len(mr.PRODUCTS) == 10
    assert mr.product_id_for_text('Boston Scientific FARAWAVE 1.0 31 mm Pulsed Field Ablation Catheter') == 'farawave'
    assert mr.product_id_for_text('Medtronic Micra AV2 leadless pacemaker') == 'micra_av2'
    assert mr.product_id_for_text('Edwards EVOQUE tricuspid valve') == 'evoque'
    assert mr.product_id_for_text('no known product here') == ''
    assert mr.product_ids_for_text('Micra AV2 and EVOQUE') == ['micra_av2', 'evoque']
    html = mr.product_follow_html(text='Boston Scientific FARAWAVE 1.0 31 mm')
    assert 'data-mr-follow-product="farawave"' in html and '关注该产品' in html and '稳定产品 ID' in html
    assert mr.product_follow_html(text='no known product') == ''
    assert 'selected_products' in mr.PRODUCT_FOLLOW_SCRIPT and 'medradar.myradar.v1' in mr.PRODUCT_FOLLOW_SCRIPT
    payload = mr.build_payload(date='2026-12-19', shown=[{'event_id': 'p1', 'kind': 'other', 'title': 'Medtronic Micra AV2 launch', 'summary': 'Micra AV2 新版本', 'company': 'Medtronic', 'importance': 4}], day_total=1, visible_total=1, only='', dates=[])
    assert len(payload['products']) == 10
    assert payload['items'][0]['product_ids'] == ['micra_av2']


def test_settings_save_persists_default_view_before_writing_prefs():
    src = mr.SCRIPT
    i = src.index("var sv=el('button','mr-btn mr-on','保存设置');")
    seg = src[i:i+1300]
    assert "prefs.default_view='my'" in seg
    assert seg.index("prefs.default_view='my'") < seg.index("savePrefs(prefs)")


def test_dialysis_console_not_surgical_robotics():
    d, _, _ = mr.match_domains({'title':'FDA 早期警示：Tablo Hemodialysis System Console','summary':'FDA警示对Tablo透析控制台进行更正'})
    assert 'surgical_robotics' not in d
    d2, _, _ = mr.match_domains({'title':'Robotic surgery surgeon console platform','summary':'手术机器人控制台'})
    assert 'surgical_robotics' in d2


def test_global_safety_lane_present():
    js = mr.SCRIPT
    for token in ['SAFETY_TAGS', 'product_recall', 'safety_alert', 'adverse_event_signal', '平台安全提醒', '不因「不感兴趣」隐藏', '在日报中定位']:
        assert token in js, token


def test_yuwell_company_in_001b():
    cat = mr.build_company_catalog([])
    assert mr.map_company_ids({'company':'鱼跃医疗（002223）'}, cat) == ['yuwell']
    assert any(c['id']=='yuwell' for c in mr.COMPANY_CATALOG)


def test_pref_backup_export_import_controls():
    js = mr.SCRIPT
    for token in ['mr-prefs-export', 'mr-prefs-import', 'mr-prefs-json', '导出设置', '导入设置', '备份与跨浏览器迁移', '请勿公开分享', '不会自动上传', '备份文本格式不正确']:
        assert token in js, token


def test_panel_accessibility_touch_targets():
    js = mr.SCRIPT
    for token in ["c.focus()", "e.key==='Tab'", "e.shiftKey", "mr-panel-overlay"]:
        assert token in js, token
    assert '.mr-tagchip button{min-width:44px;min-height:44px}' in mr.STYLE


def test_product_codes_family_in_payload():
    shown=[{'event_id':'p1','kind':'clearance','title':'510(k) clearance','summary':'','company':'','importance':2,'product_code':'DRS'}]
    p=mr.build_payload(date='2026-12-19', shown=shown, day_total=1, visible_total=1, only='', dates=[])
    it=p['items'][0]
    assert it['product_codes'] == ['DRS']
    assert it['product_family_ids'] == ['mon_patient']
    assert it['product_family_matches'][0]['category'] == '患者监护'
    shown2=[{'event_id':'p2','kind':'other','title':'x','summary':'','company':'','importance':1}]
    it2=mr.build_payload(date='2026-12-19', shown=shown2, day_total=1, visible_total=1, only='', dates=[])['items'][0]
    assert it2['product_codes'] == [] and it2['product_family_ids'] == []


def test_b_braun_punctuation_variant_maps():
    cat = mr.build_company_catalog([])
    assert mr.map_company_ids({'company':'B.Braun Medical, Inc.'}, cat) == ['b_braun']
    assert mr.map_company_ids({'company':'B Braun Medical Inc'}, cat) == ['b_braun']


def test_product_family_metadata_search_and_ui():
    item = {'event_id': 'pf1', 'kind': 'other', 'title': 'Monitor X', 'summary': '监护仪', 'company': 'Mindray', 'importance': 4, 'product_code': 'DRS'}
    p = mr.build_payload(date='2026-12-19', shown=[item], day_total=1, visible_total=1, only='', dates=['2026-12-19'])
    it = p['items'][0]
    assert it['product_codes'] == ['DRS']
    assert it['product_family_ids'] == ['mon_patient']
    assert 'drs' in it['search_text'] and '患者监护' in it['search_text']
    js = mr.SCRIPT
    for token in ['mr-product-meta', '产品码：', '产品族：', '产品族未细分（仅产品码）', '关联产品族：']:
        assert token in js, token


def test_relevance_weights_align_001a():
    js = mr.SCRIPT
    for token in ["REL_W={company:45,product:35,domain:15,tech:10,keyword:10,must:20,high:15,discovery_domain:15,discovery_tech:10,discovery_tech_a:10,discovery_keyword:10,role_default:5}", 'relevance(x.it,rs,eff)', "itemHas(item,'company_ids',eff.companies||[])"]:
        assert token in js, token


def test_nmpa_registration_change_not_clearance_in_001b():
    def cls(title, kind='approval'):
        return mr.classify_event({'kind': kind, 'title': title, 'summary': '', 'analysis': '', 'unknown': '', 'source': ''})
    et, tags = cls('九强生物（300406）：关于取得医疗器械注册证书的公告')
    assert et == 'regulatory_clearance_other'
    et2, tags2 = cls('康泰医学（300869）：关于公司医疗器械注册证变更的公告', kind='regulatory')
    assert et2 == 'regulatory_change_other' and 'regulatory_clearance_other' not in tags2
    et3, tags3 = cls('阳普医疗（300030）：关于全资子公司医疗器械产品完成延续注册的公告', kind='regulatory')
    assert et3 == 'regulatory_change_other'
    et4, _ = cls('山外山（688410）：关于自愿披露全资子公司取得医疗器械变更注册（备案）文件的公告', kind='regulatory')
    assert et4 == 'regulatory_change_other'
    et5, _ = cls('维力医疗关于公司产品获得二类医疗器械注册证的公告')
    assert et5 == 'regulatory_clearance_other'
    et6, tags6 = cls('某公司关于医疗器械注册证注销的公告', kind='regulatory')
    assert et6 == 'regulatory_change_other' and 'regulatory_clearance_other' not in tags6


def test_tabs_keyboard_and_aria():
    js = mr.SCRIPT
    for token in ['aria-controls="daily-list"', "ArrowRight", "ArrowLeft", "'Home'", "'End'", "b.tabIndex=selected?0:-1", "dl.setAttribute('role','tabpanel')", "box.setAttribute('role','status')"]:
        assert token in js, token


def test_stent_removal_device_name_not_recall():
    def cls(title, kind):
        return mr.classify_event({'kind': kind, 'title': title, 'summary': '', 'analysis': '', 'unknown': '', 'source': ''})
    et, tags = cls('Shenzhen HugeMed Medical Technical Development Co., Ltd. 获 510(k) 清关：Single use Stent Removal Cystoscope, Medical Image Processor', 'clearance')
    assert et == 'fda_510k_clearance' and 'product_recall' not in tags
    et2, tags2 = cls('FDA 召回：Brainlab SE — Navigation SW Cranial EM 1.1.5 Installer', 'regulatory')
    assert et2 == 'product_recall'
    et3, tags3 = cls('B. Braun Medical Inc. Removes Low Volume Bloodlines', 'regulatory')
    assert et3 == 'product_recall'
    et4, tags4 = cls('FDA 早期警示：Early Alert: Outset Medical Issues Correction for Tablo Hemodialysis System Console', 'regulatory')
    assert et4 == 'safety_alert' and 'product_recall' not in tags4


def test_analysis_and_unknown_do_not_pollute_classification():
    it = {'kind': 'approval', 'title': '普门科技（688389）：关于控股子公司取得医疗器械注册证的公告', 'summary': '普门科技控股子公司取得医疗器械注册证', 'analysis': '新增注册证涉及合并范围产品线，并可能影响融资安排', 'unknown': '未披露业绩影响', 'source': '巨潮资讯（中国）'}
    et, tags = mr.classify_event(it)
    assert et == 'regulatory_clearance_other'
    for bad in ('acquisition', 'financial_report', 'financing', 'investment'):
        assert bad not in tags, (bad, tags)
    assert mr.classify_event({'kind': 'other', 'title': '公司发布年度业绩预告', 'summary': '', 'analysis': '', 'unknown': ''})[0] == 'financial_report'


def test_guideline_not_demoted_by_clinical_generic():
    it = {'kind': 'clinical', 'title': 'ADA backs broader use of CGMs in new guidelines', 'summary': 'ADA新指南扩大CGM适用至非胰岛素人群', 'analysis': '', 'unknown': '', 'source': 'PubMed'}
    et, tags = mr.classify_event(it)
    assert et == 'guideline_update'
    assert 'guideline_update' in tags
    et2, tags2 = mr.classify_event({'kind': 'trial', 'title': 'A Study of X in Adults', 'summary': 'guideline related endpoints', 'analysis': '', 'unknown': '', 'source': 'ClinicalTrials.gov'})
    assert et2 in ('clinical_trial_started', 'clinical_trial_status_change', 'clinical_trial_results')


def test_production_license_classified_manufacturing_change():
    it = {'kind': 'regulatory', 'title': '宜安科技（300328）：宜安科技关于公司可降解镁骨内固定螺钉获得医疗器械生产许可证的公告', 'summary': '宜安科技可降解镁骨内固定螺钉获生产许可证', 'analysis': '', 'unknown': '', 'source': '巨潮资讯（中国）'}
    et, tags = mr.classify_event(it)
    assert et == 'manufacturing_change'
    assert 'regulatory_clearance_other' not in tags
    et2, tags2 = mr.classify_event({'kind': 'approval', 'title': '某公司取得医疗器械注册证', 'summary': '', 'analysis': '', 'unknown': ''})
    assert et2 == 'regulatory_clearance_other'


def test_8k_item_financial_report():
    et, tags = mr.classify_event({'kind': 'other', 'title': 'Valion Bio, Inc. 提交 8-K（重大事项）', 'summary': 'Valion Bio提交8-K披露重大事项', 'analysis': '', 'unknown': '', 'source': 'SEC EDGAR 8-K'})
    assert et == 'financial_report'
    assert 'financial_report' in tags


def test_pref_limits_and_import_size_guard():
    js = mr.SCRIPT
    for token in ['MR_LIMITS={selected_company_ids:200', 'selected_keywords:50', '.slice(0,lim)', "k==='selected_keywords'?60:80", 'Object.keys(EVENTS).concat(Object.keys(DATA.legacy_event_map||{}))', 'maxlength="200000"', '备份文本过长（上限 200KB）']:
        assert token in js, token


def test_finance_ipo_word_boundary():
    et, tags = mr.classify_event({'kind': 'trial', 'title': 'Comparing tVNS to rTMS and tDCS for Patients With Bipolar Depression', 'summary': '双相抑郁tVNS与rTMS/tDCS比较', 'analysis': '', 'unknown': '', 'source': 'ClinicalTrials.gov'})
    assert 'financing' not in tags and 'investment' not in tags
    assert et in ('clinical_trial_started', 'clinical_trial_status_change')
    for title in ('Company files for IPO', 'Company raises $77M to develop device'):
        et2, tags2 = mr.classify_event({'kind': 'other', 'title': title, 'summary': '', 'analysis': '', 'unknown': ''})
        assert 'financing' in tags2, (title, tags2)


def test_do_not_use_risk_is_safety_alert():
    et, tags = mr.classify_event({'kind': 'regulatory', 'title': 'MHRA：Do not use heated or frozen tummy belts for baby colic: risk of serious burns (DSI/2026/017)', 'summary': 'MHRA警告勿用加热或冷冻婴儿腹带', 'analysis': '', 'unknown': '', 'source': '英国 MHRA'})
    assert et == 'safety_alert' and 'safety_alert' in tags


def test_spinal_cord_injury_trial_not_adverse_event():
    et, tags = mr.classify_event({'kind': 'trial', 'title': 'A Study Of Oral Baclofen In Humans With Spinal Cord Injury', 'summary': '口服巴氯芬用于脊髓损伤研究', 'analysis': '', 'unknown': '', 'source': 'ClinicalTrials.gov'})
    assert 'adverse_event_signal' not in tags
    assert et in ('clinical_trial_started', 'clinical_trial_status_change')
    et2, tags2 = mr.classify_event({'kind': 'regulatory', 'title': 'FDA adverse event / injury report for device', 'summary': '', 'analysis': '', 'unknown': ''})
    assert 'adverse_event_signal' in tags2


def test_product_family_filter_controls():
    js = mr.SCRIPT
    for token in ['selected_product_families:50', 'selected_product_families:[]', "data-family-id", "familyLabel(id)", "eff.families&&eff.families.length", "'你关注的产品族：':'本次筛选产品族：'", "temp.families.forEach", "product_family_matches||[]"]:
        assert token in js, token


def test_001a_technology_catalog_filter():
    catalog = mr.technology_catalog_001a()
    assert len(catalog) == 26
    item = {'title': '嵌入式固件 MCU 低功耗设计', 'summary': '', 'analysis': '', 'unknown': '', 'company': '', 'source': ''}
    p = mr.build_payload(date='2026-12-19', shown=[item], day_total=1, visible_total=1, only='', dates=[])
    it = p['items'][0]
    assert 'embedded_software' in it['technology_ids_001a']
    assert 'embedded_software' in [t['id'] for t in p['technologies_001a']]
    item2 = {'title': '普通产品公告', 'summary': '', 'analysis': '讨论人工智能与临床试验', 'unknown': '', 'company': '', 'source': ''}
    it2 = mr.build_payload(date='2026-12-19', shown=[item2], day_total=1, visible_total=1, only='', dates=[])['items'][0]
    assert it2['technology_ids_001a'] == []
    js = mr.SCRIPT
    for token in ['selected_technologies_001a:30', 'data-tech-a-id', 'technology_ids_001a', '你关注的技术方向（001A）：', '本次筛选技术方向（001A）：', '跨领域技术（001A，可选）']:
        assert token in js, token


def test_role_defaults_soft_suggestions():
    rd = mr.role_default_catalog_001a()
    assert 'clinical_validation' in rd['clinical_research']['technologies']
    assert 'electronics_hardware' in rd['hardware_engineer']['technologies']
    assert rd.get('regulatory') == rd.get('regulatory_affairs')
    p = mr.build_payload(date='2026-12-19', shown=[], day_total=0, visible_total=0, only='', dates=[])
    assert 'role_defaults' in p and p['role_defaults']['clinical_research']['technologies']
    ids = {d['id'] for d in p['domains']}
    for r in p['role_defaults'].values():
        for d in r['domains']:
            assert d in ids
    js = mr.SCRIPT
    for token in ['role_default:5', 'DATA.role_defaults', '模板建议，不代表你的关注', '你的岗位模板（']:
        assert token in js, token


def test_role_default_hint_and_tech_meta():
    js = mr.SCRIPT
    for token in ['mr-tech-meta', '001A技术标签：', 'technology_labels_001a', 'mr-role-default-hint', '当前模板默认参考', '仅用于排序建议，不会自动关注']:
        assert token in js, token
    assert '.mr-tech-meta{' in mr.STYLE


def test_reason_click_scrolls_to_section():
    js = mr.SCRIPT
    for token in ['function reasonSection(text)', 'openPanel(\'settings\',reasonSection(text))', "companies:'mr-sec-companies'", "products:'mr-sec-products'", 'scrollIntoView({block:\'start\'})', "if(/岗位模板|模板建议/.test(text))return 'events';"]:
        assert token in js, token


def test_role_domain_mapping_001a_to_001b():
    rd = mr.role_default_catalog_001a()
    assert set(rd['algorithm_engineer']['domains']) == {'medical_software_ai', 'ecg_diagnostics', 'patient_monitoring'}
    assert set(rd['clinical_research']['domains']) == {'cardiovascular', 'electrophysiology', 'medical_software_ai'}
    assert rd['hardware_engineer']['domains'] == []
    assert set(rd['hardware_engineer']['technologies']) >= {'electronics_hardware', 'analog_frontend', 'dsp', 'energy_battery', 'emc'}
    p = mr.build_payload(date='2026-12-19', shown=[], day_total=0, visible_total=0, only='', dates=[])
    ids = {d['id'] for d in p['domains']}
    for r in p['role_defaults'].values():
        for d in r['domains']:
            assert d in ids
    assert mr.ROLE_DOMAIN_MAP_001A_001B['cardiovascular_intervention'] == 'cardiovascular'


def test_settings_section_nav():
    js = mr.SCRIPT
    for token in ['mr-sec-nav', 'data-sec-nav="products"', 'data-sec-nav="domains"', 'data-sec-nav="companies"', 'data-sec-nav="events"', 'data-sec-nav="backup"', "function scrollSettingsSection(key)", "if(b.dataset.secNav){scrollSettingsSection(b.dataset.secNav);return;}"]:
        assert token in js, token
    assert '.mr-sec-nav{' in mr.STYLE and 'position:sticky' in mr.STYLE


def test_bookmark_only_filter():
    js = mr.SCRIPT
    for token in ['onlyBookmarked:false', 'onlyBookmarked:temp.onlyBookmarked', 'data-quick="bookmarks"', "k==='bookmarks'", "仅看收藏（", '仅看收藏', "prefs.bookmarks||[]).indexOf(item.id)<0"]:
        assert token in js, token


def test_bookmark_empty_state():
    js = mr.SCRIPT
    for token in ['bookmark_empty', 'bookmark_other', '还没有收藏的情报。', '当前日报没有你的收藏。', '你共收藏了 ', '可切换到其他日期查看。']:
        assert token in js, token


def test_recent_companies_chips():
    js = mr.SCRIPT
    for token in ['mr-co-recent', 'data-recent-co', '最近选择：', 'b.dataset.recentCo', 'selectedToggle(panel.draft.selected_company_ids,_rid']:
        assert token in js, token


def test_ignored_restore_controls():
    js = mr.SCRIPT
    for token in ['mr-sec-ignored', 'data-ignored-restore', '恢复全部不感兴趣', '已隐藏 ', 'panel.draft.ignored_event_ids=[]', '(prefs.ignored_event_ids||[]).indexOf(item.id)>=0']:
        assert token in js, token

def test_search_text_includes_metadata_terms():
    items = [
        {'event_id': 'e1', 'title': 'FDA announces Class I recall of Mindray catheter', 'summary': 'Mindray recalls catheter due to risk', 'company': 'Mindray', 'sources': [], 'kind': 'regulatory'},
        {'event_id': 'e2', 'title': 'Clinical validation of AI ECG algorithm', 'summary': 'A clinical validation study of artificial intelligence ECG.', 'company': 'Philips', 'sources': [], 'kind': 'research'},
    ]
    p = mr.build_payload(date='2026-12-19', shown=items, day_total=2, visible_total=2, only='', dates=[])
    comp = {c['id']: c for c in p['companies']}
    dlab = {d['id']: d['label'] for d in p['domains']}
    for it in p['items']:
        st = it['search_text']
        assert it['event_type_label'] in st, it['event_type_label']
        for did in it['domain_ids']:
            assert dlab[did] in st, dlab[did]
        for lab in it['tech_labels']:
            assert lab in st, lab
        for lab in it['technology_labels_001a']:
            assert lab in st, lab
        for cid in it['company_ids']:
            c = comp[cid]
            for k in ('zh', 'en'):
                if c.get(k):
                    assert c[k].lower() in st, (k, c[k])
            for alias in c.get('aliases') or []:
                assert alias.lower() in st, alias


def test_8k_regulatory_kind_without_signal_is_financial_report():
    et, tags = mr.classify_event({'kind': 'regulatory', 'title': 'BIOMERICA INC 提交 8-K：EX-10.1 2 ex10-1.htm EX-10.1 Exhibit 10.1', 'summary': 'EX-10.1 2 ex10-1.htm EX-10.1 Exhibit 10.1 BIOMERICA, INC', 'source': 'SEC EDGAR 8-K'})
    assert et == 'financial_report'
    assert 'financial_report' in tags and 'regulatory_change_other' not in tags
    et2, tags2 = mr.classify_event({'kind': 'regulatory', 'title': 'Company 8-K: FDA approval and label update', 'summary': 'FDA approval of device', 'source': 'SEC EDGAR 8-K'})
    assert et2 == 'regulatory_clearance_other'
    assert 'financial_report' not in tags2


def test_product_launch_requires_product_context_for_chinese_fabu_tuichu():
    et, tags = mr.classify_event({'kind': 'other', 'title': '春立醫療：(經修訂)截至2026年6月30日止六個月之中期股息', 'summary': '春立医疗发布经修订的中期股息公告', 'source': '港交所披露易'})
    assert et == 'financial_report' and 'financial_report' in tags
    assert 'new_product_launch' not in tags
    et2, tags2 = mr.classify_event({'kind': 'other', 'title': 'MHRA：Field Safety Notices: 30 November to 4 December 2026', 'summary': 'MHRA发布一周现场安全通告汇总', 'source': '英国 MHRA'})
    assert et2 in ('product_recall', 'safety_alert') and 'new_product_launch' not in tags2
    et3, tags3 = mr.classify_event({'kind': 'other', 'title': 'Mindray launches new SpO2 sensor', 'summary': '迈瑞发布新型血氧传感器，提升低灌注测量', 'source': 'MedTech Dive'})
    assert et3 == 'new_product_launch' and 'new_product_launch' in tags3
    et4, tags4 = mr.classify_event({'kind': 'other', 'title': '迈瑞发布新一代监护仪', 'summary': '', 'source': ''})
    assert et4 == 'new_product_launch' and 'new_product_launch' in tags4


def test_recent_companies_updated_on_setting_and_onboarding_save():
    js = mr.SCRIPT
    assert 'prefs.recent_company_ids=uniq((panel.draft.selected_company_ids||[]).concat(keep||[])).slice(0,12)' in js
    assert 'prefs.recent_company_ids=uniq((panel.draft.selected_company_ids||[]).concat(prefs.recent_company_ids||[])).slice(0,12)' in js


def test_saved_preferences_summary():
    js = mr.SCRIPT
    for token in ['mr-saved-summary', '已保存关注：', '尚未保存关注条件；当前“我的情报”显示全部情报。', '岗位模板 ', '（仅参考）', '修改关注', '去设置']:
        assert token in js, token
    assert '.mr-saved-summary{' in mr.STYLE



def test_saved_summary_clickable_sections():
    js = mr.SCRIPT
    for token in ['bb.dataset.summarySec', "openPanel('settings',bb.dataset.summarySec)", "['企业 '+", "'companies']", "'products']", "'domains']", "'events']"]:
        assert token in js, token


def test_prefs_backup_textarea_accessible_name():
    js = mr.SCRIPT
    assert 'id="mr-prefs-json" aria-label="偏好备份文本（导出/导入）"' in js


def test_safety_toggle_and_summary_aria():
    js = mr.SCRIPT
    for token in ['role="region" aria-label="已保存关注摘要"', 'data-mr-safety-toggle aria-expanded="', 'aria-controls="mr-safety-list"', 'id="mr-safety-list"']:
        assert token in js, token


def test_reset_all_requires_second_click():
    js = mr.SCRIPT
    for token in ['resetAll.dataset.armed', '再点一次确认重置', '重置全部偏好', "toast(_saved?'已重置全部偏好'"]:
        assert token in js, token


def test_discovery_integrates_001a_technologies():
    js = mr.SCRIPT
    for token in ['discovery_tech_a:10', "activeSavedTechA().length||prefs.selected_keywords.length", "itemHas(item,'technology_ids_001a',aa)", "_effTechA", "'001A技术 '+techALabel(id)", "REL_W.discovery_tech_a"]:
        assert token in js, token


def test_discovery_empty_state():
    js = mr.SCRIPT
    for token in ['雷达发现暂时没有新的匹配信号。', "emptyBlock(empty,'discovery'", '当前没有符合雷达发现条件的新企业/技术信号。可调整技术方向/关键词，或查看全部情报。', "if(kind==='discovery'){var adj2", '调整关注范围']:
        assert token in js, token


def test_panel_focus_restored_after_render():
    js = mr.SCRIPT
    for token in ['function _capturePanelFocus()', 'function _restorePanelFocus()', "_panelFocus={attr:attr,val:ds[k],tag:ae.tagName,secId:", 'try{e.focus();}', "input:not([type=hidden]):not([disabled])", '_capturePanelFocus();']:
        assert token in js, token


def test_pref_limits_enforced_immediately():
    js = mr.SCRIPT
    for token in ["收藏已达上限 '+MR_LIMITS.bookmarks", "已标记不感兴趣达上限 '+MR_LIMITS.ignored_event_ids", 'id="mr-kw-input" maxlength="60"', "inp.value.trim().slice(0,60)", "自定义关键词最多 '+MR_LIMITS.selected_keywords"]:
        assert token in js, token


def test_clear_section_buttons():
    js = mr.SCRIPT
    for token in ['data-clear="products">清空已选产品/产品族', 'data-clear="tech">清空已选技术方向/001A/关键词', 'data-clear="events">清空已选重点事件/重要性规则', "panel.draft.selected_products=[];panel.draft.selected_product_families=[];", "panel.draft.selected_technologies_001a=[];panel.draft.selected_keywords=[];", "panel.draft.selected_event_types=[];panel.draft.priority_rules={};"]:
        assert token in js, token


def test_onboarding_summary_all_dimensions():
    js = mr.SCRIPT
    for token in ['你已设置：', '产品/型号 <b>', '产品族 <b>', '001A技术 <b>', '关键词 <b>', '重点事件类型 <b>', '岗位模板 <b>', '（仅参考，不自动关注）', '尚未选择关注条件；之后可在“我的关注 / 重要性设置”中调整。']:
        assert token in js, token


def test_prefs_export_selects_textarea():
    js = mr.SCRIPT
    for token in ['ta.focus();ta.select();', '已生成备份文本并选中，请复制保存；不要公开分享']:
        assert token in js, token


def test_bookmark_and_ignore_aria_pressed():
    js = mr.SCRIPT
    for token in ["mark.setAttribute('aria-pressed',_mk?'true':'false');", "no.setAttribute('aria-pressed',_ig?'true':'false');"]:
        assert token in js, token


def test_tech_search_filters_001a_catalog():
    js = mr.SCRIPT
    for token in ['data-ta-search', 'mr-tech-a-nohit', "l.style.display=hit?'':'none'", '没有匹配的 001A 技术。', "var _hit=!_taSearch||_hay.indexOf(_taSearch)>=0"]:
        assert token in js, token


def test_bookmarks_and_event_filter_clear_buttons():
    js = mr.SCRIPT
    for token in ['data-clear="bookmarks">清空全部收藏（', '条，跨日期）', "if(b.dataset.clear==='bookmarks'){panel.draft.bookmarks=[];", 'data-clear="event-filter">清空已选事件类型', "if(b.dataset.clear==='event-filter'){panel.draft.selected_event_types=[];"]:
        assert token in js, token


def test_tech_search_no_domain_hint():
    js = mr.SCRIPT
    for token in ['mr-tech-nohit', '没有匹配的技术方向/领域。', '_visDom', "_tq&&!_visDom"]:
        assert token in js, token


def test_discovery_reduce_supports_001a_tech():
    js = mr.SCRIPT
    for token in ['function activeSavedTechA(){', 'aa=activeSavedTechA()', "var ta=(eff.techA||[]).filter(function(x){return muted.indexOf(x)<0;});", "(it.technology_ids_001a||[]).filter(function(id){return (prefs.selected_technologies_001a||[]).indexOf(id)>=0;})", "var _md=mutedDomains();var tl=[]", "(eff.techA||[]).forEach(function(id){if(_md.indexOf(id)<0"]:
        assert token in js, token


def test_discovery_reduce_keyword_no_false_mute():
    js = mr.SCRIPT
    assert "if(!targets.length){toast('该条来自关键词匹配，请在设置中调整关键词');return;}" in js
    assert 'targets=(it.domain_ids||[]).slice(0,1)' not in js
    for token in ["eff.domains.forEach(function(id){if(_md.indexOf(id)<0&&item.domain_ids.indexOf(id)>=0)", "eff.tech.forEach(function(id){if(_md.indexOf(id)<0&&item.tech_ids.indexOf(id)>=0)"]:
        assert token in js, token


def test_keyword_hint_limits_and_duplicate_feedback():
    js = mr.SCRIPT
    for token in ['最多 50 个，每个最长 60 字', "if(panel.draft.selected_keywords.indexOf(_kv)>=0){toast('该关键词已存在');return;}", "if(panel.draft.selected_keywords.length>=MR_LIMITS.selected_keywords){toast('自定义关键词最多 '+MR_LIMITS.selected_keywords+' 个');return;}"]:
        assert token in js, token


def test_tech_search_trims_whitespace():
    js = mr.SCRIPT
    for token in ["var _domShown=0;var _domQ=(panel.techSearch||'').trim().toLowerCase();", "if(_domQ&&dq.indexOf(_domQ)<0", "var _tq=(t.value||'').trim().toLowerCase();", "s.hidden=!!(_tq&&s.textContent.toLowerCase().indexOf(_tq)<0)", "_nhd.style.display=(_tq&&!_visDom)?'':'none';"]:
        assert token in js, token


def test_follow_scripts_use_same_store_as_main():
    store = 'medradar.myradar.v1'
    assert "var STORE='" + store + "'" in mr.SCRIPT
    assert "var STORE='" + store + "'" in mr.COMPANY_FOLLOW_SCRIPT
    assert "var STORE='" + store + "'" in mr.PRODUCT_FOLLOW_SCRIPT


def test_follow_scripts_respect_limits():
    cf = mr.COMPANY_FOLLOW_SCRIPT
    pf = mr.PRODUCT_FOLLOW_SCRIPT
    assert 'var LIMIT=200;' in cf
    assert "关注企业已达上限 '+LIMIT+' 家" in cf
    assert "if(i<0&&arr.length>=LIMIT){note.textContent='关注企业已达上限 " in cf
    assert 'var LIMIT=50;' in pf
    assert "关注产品已达上限 '+LIMIT+' 个" in pf
    assert "if(i<0&&arr.length>=LIMIT){note.textContent='关注产品已达上限 " in pf


def test_follow_notes_are_live_regions():
    c = mr.company_follow_html('Philips Medical Systems Nederland B.V.', '413819707')
    p = mr.product_follow_html(text='Boston Scientific FARAWAVE 1.0 31 mm')
    for h, cls in ((c, 'mr-follow-note'), (p, 'mr-product-follow-note')):
        assert 'class="' + cls + ' small muted" role="status" aria-live="polite"' in h


def test_legacy_store_migrates_to_main_store():
    legacy = 'medaradar.myradar.v1'
    store = 'medradar.myradar.v1'
    assert "var LEGACY_STORE='" + legacy + "'" in mr.SCRIPT
    assert "localStorage.getItem(LEGACY_STORE)" in mr.SCRIPT
    assert "localStorage.setItem(STORE,JSON.stringify(migrated));localStorage.removeItem(LEGACY_STORE)" in mr.SCRIPT
    for script in (mr.COMPANY_FOLLOW_SCRIPT, mr.PRODUCT_FOLLOW_SCRIPT):
        assert "var LEGACY_STORE='" + legacy + "'" in script
        assert "raw=localStorage.getItem(LEGACY_STORE);if(raw){try{localStorage.setItem(STORE,raw);localStorage.removeItem(LEGACY_STORE);}" in script
        assert "var STORE='" + store + "'" in script


def test_escape_clears_panel_inputs_before_close():
    js = mr.SCRIPT
    for token in ["if(e.key==='Escape'){var _tg=e.target;", "_tg.id==='mr-tech-q'||_tg.id==='mr-co-q'||_tg.id==='mr-kw-input'", "_tg.value='';", "_tg.id!=='mr-kw-input'", "dispatchEvent(new Event('input',{bubbles:true}))", "closePanel();return;"]:
        assert token in js, token


def test_removed_control_focus_falls_back_to_section():
    js = mr.SCRIPT
    for token in ["var _sec=ae.closest?ae.closest('.mr-sec'):null;", "secId:_sec&&_sec.id?_sec.id:''", "if(pf.secId){var _sc=document.getElementById(pf.secId);", "_cand[j].offsetWidth||_cand[j].offsetHeight"]:
        assert token in js, token


def test_attr_fallback_focuses_first_visible_body_control():
    js = mr.SCRIPT
    for token in ["var _fb=document.getElementById('mr-panel-body');", "var _fbc=_fb.querySelectorAll(", "_fbc[K].offsetWidth||_fbc[K].offsetHeight"]:
        assert token in js, token


def test_onboarding_finish_focuses_selected_tab():
    js = mr.SCRIPT
    for token in ["skip.addEventListener('click',function(){prefs.onboarded=true;savePrefs(prefs);renderAll();var _mt=document.querySelector('#mr-tabs button[aria-selected=\"true\"]');", "ui.mode=hasSavedPrefs()?'my':'all';closePanel();renderAll();var _mt=", "close.addEventListener('click',function(){closePanel();renderAll();var _mt="]:
        assert token in js, token


def test_onboarding_skip_step4_saves_prefs():
    js = mr.SCRIPT
    token = "skip.addEventListener('click',function(){if(panel.step===4){panel.draft.onboarded=true;prefs=sanitize(panel.draft);"
    assert token in js


def test_toggle_chips_have_aria_pressed():
    js = mr.SCRIPT
    for token in ["aria-pressed=\"'+(on?'true':'false')+'\" data-recent-co=", "aria-pressed=\"'+(panel.sector===s?'true':'false')+'\" data-sector=", "aria-pressed=\"'+(tpl===t.id?'true':'false')+'\" data-template=", "aria-pressed=\"'+(panel.draft.role_template===t.id?'true':'false')+'\" data-template="]:
        assert token in js, token


def test_toast_removal_restores_tab_focus():
    js = mr.SCRIPT
    for token in ["undo();box.remove();var _t=document.querySelector('#mr-tabs button[aria-selected=\"true\"]');", "var _removeToast=function(){if(!box.parentNode)return;if(box.contains(document.activeElement)){_tt=setTimeout(_removeToast,1500);return;}box.remove();};"]:
        assert token in js, token


def test_renderall_keeps_card_action_focus():
    js = mr.SCRIPT
    for token in ["var _ae=document.activeElement,_rfocus=null,_afocus=false;", "var _arow=_ae.closest('#daily-list>li');", "_rfocus={idx:_arow.dataset.mrIndex,act:_ae.dataset.mrAction};", "var _rb=rows[_ri].querySelector('[data-mr-action=\"'+_rfocus.act+'\"]');", "if(_rback){var _md=_rback.closest?_rback.closest('details.mr-more'):null;if(_md)_md.open=true;try{_rback.focus();}catch(_e){}}else{var _rt=document.querySelector('#mr-tabs button[aria-selected=\"true\"]');"]:
        assert token in js, token


def test_safety_toggle_and_locate_focus():
    js = mr.SCRIPT
    for token in ["renderAll();var _st=safetyEl.querySelector('[data-mr-safety-toggle]');if(_st){try{_st.focus();}catch(_e){}}}", "var _sfs=row.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]),select:not([disabled])');for(var _si=0;_si<_sfs.length;_si++)"]:
        assert token in js, token


def test_active_chip_and_summary_opener_focus():
    js = mr.SCRIPT
    for token in ["var _ae=document.activeElement,_rfocus=null,_afocus=false;", "if(_ae.closest('#mr-active'))_afocus=true;", "else if(_afocus){var _rt=document.querySelector('#mr-tabs button[aria-selected=\"true\"]');", "if(document.activeElement===document.body){var _mt=document.querySelector('#mr-tabs button[aria-selected=\"true\"]');"]:
        assert token in js, token


def test_safety_locate_tries_all_candidates():
    js = mr.SCRIPT
    assert "var _sfs=row.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]),select:not([disabled])');for(var _si=0;_si<_sfs.length;_si++){try{_sfs[_si].focus();}catch(_e){}if(document.activeElement===_sfs[_si])break;}" in js


def test_panel_focus_keys_cover_product_family_events_disc():
    js = mr.SCRIPT
    key_list = "'productId','familyId','eventFilter','discToggle','discRestore','ignoredRestore'"
    assert key_list in js
    for token in ["renderAll();var _dt=document.querySelector('#mr-tabs button[aria-selected=\"true\"]');", "renderAll();var _dt2=document.querySelector('#mr-tabs button[aria-selected=\"true\"]');"]:
        assert token in js, token


def test_keyword_add_refocuses_input():
    js = mr.SCRIPT
    token = "renderPanel();var _ki=document.getElementById('mr-kw-input');if(_ki){try{_ki.focus();}catch(_e){}}}"
    assert token in js


def test_toast_timer_pauses_on_focus_or_hover():
    js = mr.SCRIPT
    for token in ["box.addEventListener('focusin',function(){clearTimeout(_tt);});", "box.addEventListener('focusout',function(){if(box.parentNode&&!box.contains(document.activeElement)&&!box.matches(':hover')){clearTimeout(_tt);_tt=setTimeout(_removeToast,4500);}});", "box.addEventListener('mouseenter',function(){clearTimeout(_tt);});", "_tt=setTimeout(_removeToast,1500);return;"]:
        assert token in js, token


def test_empty_state_buttons_restore_focus():
    js = mr.SCRIPT
    for token in ["var _ef=dd.querySelector('a');if(_ef){try{_ef.focus();}catch(_e){}}", "renderAll();var _et=document.querySelector('#mr-tabs button[aria-selected=\"true\"]');if(_et){try{_et.focus();}catch(_e){}}", "renderAll();var _et2=document.querySelector('#mr-tabs button[aria-selected=\"true\"]');if(_et2){try{_et2.focus();}catch(_e){}}", "renderAll();var _et3=document.querySelector('#mr-tabs button[aria-selected=\"true\"]');if(_et3){try{_et3.focus();}catch(_e){}}"]:
        assert token in js, token


def test_slash_shortcut_focuses_search():
    js = mr.SCRIPT
    for token in ["aria-keyshortcuts=\"/\"", "placeholder=\"在当前结果中搜索（按 / 聚焦）\"", "aria-live=\"polite\" aria-atomic=\"true\"", "if(e.key!=='/'||e.ctrlKey||e.metaKey||e.altKey||panel.open)return;", "t.tagName==='INPUT'||t.tagName==='TEXTAREA'||t.tagName==='SELECT'||t.isContentEditable"]:
        assert token in js, token


def test_main_search_escape_clears_query():
    js = mr.SCRIPT
    token = "document.getElementById('mr-q').addEventListener('keydown',function(e){if(e.key==='Escape'&&(this.value||ui.query)){if(e.preventDefault)e.preventDefault();this.value='';ui.query='';renderAll();}});"
    assert token in js


def test_toast_replacement_preserves_focus():
    js = mr.SCRIPT
    for token in ["var old=document.querySelector('.mr-toast');var _oldFocus=!!(old&&old.contains(document.activeElement));if(old)old.remove();", "if(_oldFocus){var _nf=box.querySelector('button');if(_nf){try{_nf.focus();}catch(_e){}}else{var _nt=document.querySelector('#mr-tabs button[aria-selected=\"true\"]');if(_nt){try{_nt.focus();}catch(_e){}}}}"]:
        assert token in js, token


def test_search_and_quick_landmark_semantics():
    js = mr.SCRIPT
    for token in ["<div class=\"mr-searchbar\" role=\"search\" aria-label=\"搜索与排序\">", "aria-controls=\"daily-list\" aria-describedby=\"mr-stats\"", "<select id=\"mr-sort\" aria-label=\"排序方式\" aria-controls=\"daily-list\">", "<div class=\"mr-quick\" id=\"mr-quick\" role=\"group\" aria-label=\"快捷筛选\">", "<div class=\"mr-active\" id=\"mr-active\" role=\"region\" aria-label=\"当前临时筛选\">"]:
        assert token in js, token


def test_onboard_summary_title_says_complete():
    js = mr.SCRIPT
    assert "if(panel.mode==='onboard')return panel.step>=5?'设置我的雷达 · 设置完成':'设置我的雷达 · 第 '+panel.step+'/4 步';" in js


def test_focus_visible_outline_styles():
    css = mr.STYLE
    for token in [".mr-root :focus-visible,.mr-overlay :focus-visible,.mr-toast :focus-visible{outline:2px solid var(--accent,#0b5fd1);outline-offset:2px}", "@media (forced-colors:active){.mr-root :focus-visible,.mr-overlay :focus-visible,.mr-toast :focus-visible{outline:2px solid Highlight}}"]:
        assert token in css, token


def test_card_company_and_tech_aria_pressed():
    js = mr.SCRIPT
    for token in ["fav.setAttribute('aria-pressed',has?'true':'false');", "tech.setAttribute('aria-pressed',t?'true':'false');"]:
        assert token in js, token


def test_card_company_toggle_off():
    js = mr.SCRIPT
    for token in ["toast('已取消关注企业：'+companyLabel(cid));", "if(prefs.selected_company_ids.indexOf(cid)>=0){prefs.selected_company_ids=prefs.selected_company_ids.filter(function(x){return x!==cid;});"]:
        assert token in js, token


def test_region_landmarks_for_banner_safety_discovery():
    js = mr.SCRIPT
    for token in ["if(!root.getAttribute('role'))root.setAttribute('role','region');if(!root.getAttribute('aria-label'))root.setAttribute('aria-label','我的雷达');", '<div class=\"mr-banner\" id=\"mr-banner\" role=\"region\" aria-label=\"我的雷达设置引导\"></div>', '<div class=\"mr-safety\" id=\"mr-safety\" role=\"region\" aria-label=\"平台安全提醒\" hidden></div>', '<div class=\"mr-discovery-bar\" id=\"mr-discovery-bar\" role=\"region\" aria-label=\"雷达发现提示\" hidden></div>']:
        assert token in js, token


def test_card_actions_have_context_aria_labels():
    js = mr.SCRIPT
    for token in ["function actionContext(it){var c=(it.company_names&&it.company_names[0])||'';", "acts.setAttribute('role','group');acts.setAttribute('aria-label','情报操作');", "src.setAttribute('aria-label','原始文件'+(_ctx0?'：'+_ctx0:''));", "fav.setAttribute('aria-label',fav.textContent+(_ctx?'：'+_ctx:''));", "det.setAttribute('aria-label','查看详情'+(_ctx?'：'+_ctx:''));"]:
        assert token in js, token


def test_safety_locate_and_source_context_labels():
    js = mr.SCRIPT
    for token in ["aria-label=\"'+esc('原始文件：'+label)+'\">原始文件</a>", "aria-label=\"'+esc('在日报中定位：'+label)+'\">在日报中定位</button>"]:
        assert token in js, token


def test_toast_focusout_does_not_restart_while_hovered():
    js = mr.SCRIPT
    assert "box.addEventListener('focusout',function(){if(box.parentNode&&!box.contains(document.activeElement)&&!box.matches(':hover')){clearTimeout(_tt);_tt=setTimeout(_removeToast,4500);}});" in js


def test_mobile_keyboard_hints_on_search_inputs():
    js = mr.SCRIPT
    for token in ['<input type="search" id="mr-q" autocomplete="off" enterkeyhint="search" autocapitalize="off" spellcheck="false"', '<input type="search" id="mr-co-q" enterkeyhint="search" autocapitalize="off" spellcheck="false"', '<input type="search" id="mr-tech-q" enterkeyhint="search" autocapitalize="off" spellcheck="false"', '<input type="text" id="mr-kw-input" maxlength="60" autocapitalize="off" spellcheck="false"']:
        assert token in js, token


def test_panel_opener_aria_expanded_state():
    js = mr.SCRIPT
    for token in ["panel.opener.setAttribute('aria-haspopup','dialog');panel.opener.setAttribute('aria-controls','mr-panel-overlay');panel.opener.setAttribute('aria-expanded','true');", "function closePanel(){var p=document.getElementById('mr-panel-overlay');if(panel.opener&&panel.opener.setAttribute){try{panel.opener.setAttribute('aria-expanded','false');}catch(_e){}}"]:
        assert token in js, token


def test_card_company_and_tech_follow_limits():
    js = mr.SCRIPT
    for token in ["if(prefs.selected_company_ids.length>=MR_LIMITS.selected_company_ids){toast('关注企业已达上限 '+MR_LIMITS.selected_company_ids+' 家');return;}", "if(prefs.selected_domains.length>=MR_LIMITS.selected_domains){toast('关注技术方向已达上限 '+MR_LIMITS.selected_domains+' 个');return;}"]:
        assert token in js, token


def test_reduce_muted_domains_limit():
    js = mr.SCRIPT
    for token in ["if(oldM.length>=MR_LIMITS.discovery_muted_domains&&_wasNew){toast('被减少的推荐已达上限 '+MR_LIMITS.discovery_muted_domains+' 个，请在设置中恢复');return;}", "prefs.discovery_muted_domains=_merged.slice(0,MR_LIMITS.discovery_muted_domains);"]:
        assert token in js, token


def test_panel_checkbox_limits():
    js = mr.SCRIPT
    for token in ["function _cap(arr,lim,id,msg){if(t.checked&&arr.length>=lim&&arr.indexOf(id)<0){t.checked=false;toast(msg+'已达上限 '+lim+' 个');return false;}return true;}", "if(_cap(panel.draft.selected_company_ids,MR_LIMITS.selected_company_ids,t.dataset.co,'关注企业'))", "if(_cap(panel.draft.selected_domains,MR_LIMITS.selected_domains,t.dataset.dom,'关注领域'))", "if(_cap(panel.draft.selected_event_types,MR_LIMITS.selected_event_types,t.dataset.eventFilter,'临时事件类型'))"]:
        assert token in js, token


def test_discovery_tab_does_not_overwrite_default_view():
    js = mr.SCRIPT
    assert "ui.mode=m;if(m!=='discovery'){prefs.default_view=m;savePrefs(prefs);}renderAll();" in js


def test_storage_failure_warning_and_toasts():
    js = mr.SCRIPT
    for token in ["if(!storageOk)parts.push('浏览器存储写入失败：本次更改仅在当前页面有效，刷新或关闭后不会保留');", "toast(_saved?'设置已保存，我的情报已更新':'浏览器无法保存设置，本次设置仅在当前页面生效');", "toast(_saved?'已保存为我的关注':'浏览器无法保存设置，本次操作仅在当前页面生效');", "toast(_saved?'已重置全部偏好':'浏览器无法保存设置，本次操作仅在当前页面生效');"]:
        assert token in js, token


def test_cross_tab_storage_sync():
    js = mr.SCRIPT
    token = "window.addEventListener('storage',function(e){if(e.key!==STORE)return;if(panel.open){_pendingStorage=true;return;}syncPrefsFromStorage();});"
    assert token in js


def test_card_actions_warn_on_storage_failure():
    js = mr.SCRIPT
    for token in ["savePrefs(prefs);if(!storageOk)toast('浏览器无法保存设置，本次操作仅在当前页面生效');renderAll();return;", "else toast(had?'已取消不感兴趣':'已标记不感兴趣，我的情报中不再显示',function(){", "if(!storageOk)toast('浏览器无法保存设置，本次操作仅在当前页面生效');else toast('已减少此类推荐，可在设置中恢复',function(){"]:
        assert token in js, token


def test_pending_cross_tab_sync_applies_after_panel_close():
    js = mr.SCRIPT
    for token in ["var _pendingStorage=false;", "window.addEventListener('storage',function(e){if(e.key!==STORE)return;if(panel.open){_pendingStorage=true;return;}syncPrefsFromStorage();});", "if(_pendingStorage){_pendingStorage=false;syncPrefsFromStorage();}"]:
        assert token in js, token


def test_company_list_limit_raised_to_200_with_hint():
    js = mr.SCRIPT
    for token in ["shown.slice(0,200).forEach(function(c){var on=sel.indexOf(c.id)>=0;", "if(shown.length>200)h+='<p class=\"mr-hint\" id=\"mr-co-limit\">匹配较多，仅显示前 200 家；请继续输入缩小范围。</p>';"]:
        assert token in js, token


def test_follow_scripts_sync_on_storage_event():
    for script in (mr.COMPANY_FOLLOW_SCRIPT, mr.PRODUCT_FOLLOW_SCRIPT):
        assert "window.addEventListener('storage',function(e){if(e.key===STORE||e.key===LEGACY_STORE){paint();if(note)note.textContent='';}});" in script


def test_onboard_later_label_is_accurate():
    js = mr.SCRIPT
    assert "var close=el('button','mr-btn','稍后查看');" in js
    assert '稍后再设置' not in js


def test_my_radar_stats_are_view_independent():
    js = mr.SCRIPT
    for token in [
        "function matchStatsEff(item,eff,customImportance){",
        "function personalMatch(item){if(!hasSavedPrefs())return false;",
        "尚未设置关注方向",
        "个人相关 <b>'",
        "个人优先 <b>'",
        "平台重要 <b>'",
        "今日新增 <b>'",
        "个人收藏 <b>'",
        "临时筛选结果 <b>'",
        "当前展示 <b>'",
    ]:
        assert token in js, token
    # 个人相关统计不得再取自随视图变化的 c.base.length
    assert "var related=c.base.length" not in js
    assert "与你关注方向相关 <b>" not in js


def test_my_radar_payload_uses_001a_shared_classification():
    from medradar.myradar import load_catalogs, classify_event as classify_001a
    from medradar.myradar.daily_adapter import daily_item_to_event
    from medradar.myradar import compat_001b

    item = {
        "title": "FDA 510(k) clearance for Mindray patient monitor",
        "summary": "Mindray received FDA 510(k) clearance for its patient monitoring system with ECG and SpO2.",
        "company": "迈瑞医疗", "kind": "regulatory", "source": "FDA",
        "event_id": "consistency-demo-1", "importance": 4,
    }
    payload = mr.build_payload(date="2026-12-20", shown=[item], day_total=1, visible_total=1,
                               only="", dates=["2026-12-20"])
    row = payload["items"][0]
    cats = load_catalogs()
    classified = classify_001a(daily_item_to_event(item), cats)
    a_events = set(classified.get("event_type_ids") or [])
    a_domains = {compat_001b.A_DOMAIN_TO_B.get(str(x), str(x)) for x in (classified.get("domain_ids") or [])}
    a_tech = set(classified.get("technology_ids") or [])
    a_companies = {compat_001b.A_COMPANY_TO_B_LEGACY.get(str(x), str(x)) for x in (classified.get("company_ids") or [])}
    b_companies = {x for x in row["company_ids"] if not (str(x).startswith("day:") or str(x).startswith("duns:"))}
    assert set(row["event_tags"]) == a_events
    assert set(row["domain_ids"]) == a_domains
    assert set(row["technology_ids_001a"]) == a_tech
    assert b_companies == a_companies
    assert row["event_type"] in a_events


def test_card_actions_grouped_and_zh_title_deduplicated():
    js = mr.SCRIPT
    for token in [
        "var more=el('details','mr-more');var msum=el('summary','mr-btn mr-btn-sm','更多操作');",
        "[detail,src,mark].forEach(function(x){acts.appendChild(x);});",
        "[fav,tech,no,reduce].forEach(function(x){mpanel.appendChild(x);});",
        "if(_p&&_p.tagName==='P'&&(_p.textContent||'').trim()===_st){_p.className='mr-zh-title';",
        "if(_md)_md.open=true;",
    ]:
        assert token in js, token


def test_showcase_nav_compacts_at_768():
    from medradar.radar import showcase_theme
    assert '@media(min-width:761px) and (max-width:820px)' in showcase_theme.CSS
    assert 'header nav > a,.nav-more>summary{padding-left:6px;padding-right:6px;font-size:12.8px}' in showcase_theme.CSS


def test_history_payload_dedupes_across_days_and_reports_coverage(tmp_path):
    import json
    d1 = {"items": [{"event_id": "hist-e1", "title": "Mindray patient monitor FDA clearance", "summary": "迈瑞患者监护获FDA批准", "company": "迈瑞医疗", "kind": "approval", "importance": 4, "repeat_of": None, "sources": []}]}
    d2 = {"items": [{"event_id": "hist-e1", "title": "Mindray patient monitor FDA clearance", "summary": "迈瑞患者监护获FDA批准", "company": "迈瑞医疗", "kind": "approval", "importance": 4, "repeat_of": "2026-12-19", "sources": []}, {"event_id": "hist-e2", "title": "Philips recall", "summary": "飞利浦召回", "company": "飞利浦", "kind": "recall", "importance": 5, "repeat_of": None, "sources": []}]}
    (tmp_path / "2026-12-19.json").write_text(json.dumps(d1), encoding="utf-8")
    (tmp_path / "2026-12-20.json").write_text(json.dumps(d2), encoding="utf-8")
    h = mr.build_history_payload(days=7, end="2026-12-20", root=tmp_path)
    assert h["coverage_days"] == 2 and h["truncated"] is True
    assert h["start"] == "2026-12-19" and h["end"] == "2026-12-20"
    by_id = {x["id"]: x for x in h["items"]}
    assert set(by_id) == {"hist-e1", "hist-e2"}
    e1 = by_id["hist-e1"]
    assert e1["first_date"] == "2026-12-19" and e1["last_date"] == "2026-12-20"
    assert e1["occurrences"] == 2 and e1["status"] == "repeat" and e1["fresh"] is False
    assert e1["event_type"] == "fda_510k_clearance"
    assert by_id["hist-e2"]["status"] == "first" and by_id["hist-e2"]["fresh"] is True
    h30 = mr.build_history_payload(days=30, end="2026-12-20", root=tmp_path)
    assert h30["requested_days"] == 30 and h30["truncated"] is True


def test_my_radar_mobile_banner_buttons_are_44px_and_external_links_use_noreferrer():
    from medradar.radar import my_radar_assets as assets
    assert ".mr-banner .mr-btn{min-height:44px}" in assets.STYLE
    assert "noopener noreferrer nofollow" in assets.SCRIPT
    assert "noopener nofollow" not in assets.SCRIPT


def test_payload_carries_identifier_for_safety_list():
    it = {'event_id': 'e1', 'kind': 'regulatory', 'title': 'FDA 召回：Mindray DS USA — BeneVision', 'summary': '软件设计', 'company': 'Mindray DS USA', 'importance': 5, 'identifier': 'recall:Z-0739-2027'}
    p = mr.build_payload(date='2026-12-29', shown=[it], day_total=1, visible_total=1, only='', dates=['2026-12-29'])
    assert p['items'][0]['identifier'] == 'recall:Z-0739-2027'


def test_safety_badge_keeps_record_keys_but_hides_surrogates_and_descriptors():
    """R192: the safety badge is for a recognizable record key, not internal plumbing."""
    assert mr._display_identifier('recall:Z-0739-2027') == 'Z-0739-2027'
    assert mr._display_identifier('maude:50086458') == '50086458'
    assert mr._display_identifier('bfarm_fsn:54286-26') == '54286-26'
    assert mr._display_identifier('mhra_alerts:nova-biomedical-statstrip') == 'nova-biomedical-statstrip'
    assert mr._display_identifier('health_canada:counterfeit-laser-hair') == 'counterfeit-laser-hair'
    # The four FDA early alerts on 2026-12-30 carry random surrogate UUIDs.
    assert mr._display_identifier('fda-alert:e75b452b-3dc1-4868-b89b-5f0431b04bbe') == ''
    assert mr._display_identifier('E75B452B-3DC1-4868-B89B-5F0431B04BBE') == ''
    # MAUDE channel identifiers are manufacturer:product search descriptors here.
    assert mr._display_identifier('maude:CAREFUSION 303, INC.:ALARIS SYSTEM') == ''
    assert mr._display_identifier('maude:PHILIPS MEDIZIN SYSTEME BÖBLINGEN GMBH:INTELLIVUE') == ''
    assert mr._display_identifier('recall:') == ''
    assert mr._display_identifier('') == ''
    assert mr._display_identifier(None) == ''


def test_safety_payload_keeps_raw_id_but_only_exposes_reader_identifier_for_display():
    from medradar.radar import my_radar_assets as assets
    uuid = 'e75b452b-3dc1-4868-b89b-5f0431b04bbe'
    shown = [
        {'event_id': 'alert1', 'kind': 'regulatory', 'title': 'FDA 早期警示：Boston Scientific Removes WATCHMAN FLX',
         'summary': '早期警示', 'company': 'Boston Scientific', 'importance': 5, 'identifier': 'fda-alert:' + uuid},
        {'event_id': 'm1', 'kind': 'regulatory', 'title': 'MAUDE 不良事件：CAREFUSION 303, INC. — Alaris System',
         'summary': '报告 5 例', 'company': 'CareFusion', 'importance': 3,
         'identifier': 'maude:CAREFUSION 303, INC.:ALARIS SYSTEM'},
        {'event_id': 'recall1', 'kind': 'regulatory', 'title': 'FDA 召回：Mindray DS USA — BeneVision',
         'summary': '软件设计', 'company': 'Mindray DS USA', 'importance': 5, 'identifier': 'recall:Z-0739-2027'},
    ]
    p = mr.build_payload(date='2026-12-30', shown=shown, day_total=3, visible_total=3, only='', dates=['2026-12-30'])
    rows = {row['id']: row for row in p['items']}
    assert rows['alert1']['identifier'] == 'fda-alert:' + uuid  # raw value still available to data consumers
    assert rows['alert1']['display_identifier'] == ''
    assert 'WATCHMAN FLX' in rows['alert1']['title']
    assert rows['m1']['identifier'] == 'maude:CAREFUSION 303, INC.:ALARIS SYSTEM'
    assert rows['m1']['display_identifier'] == ''
    assert rows['recall1']['identifier'] == 'recall:Z-0739-2027'
    assert rows['recall1']['display_identifier'] == 'Z-0739-2027'
    assert "var _ref=String(it.display_identifier||'')" in assets.SCRIPT
    assert "String(it.identifier||'')" not in assets.SCRIPT


def test_history_payload_filters_display_identifier_without_mutating_raw(tmp_path):
    import json
    d = {'items': [{'event_id': 'hist-alert', 'title': 'FDA 早期警示：ICU Medical Updates Instructions',
                    'summary': '使用说明更新', 'company': 'ICU Medical', 'kind': 'regulatory', 'importance': 4,
                    'identifier': 'fda-alert:c7cec1af-d993-47f8-b309-c9ed220c1670', 'sources': []}]}
    (tmp_path / '2026-12-30.json').write_text(json.dumps(d), encoding='utf-8')
    h = mr.build_history_payload(days=1, end='2026-12-30', root=tmp_path)
    row = h['items'][0]
    assert row['identifier'] == 'fda-alert:c7cec1af-d993-47f8-b309-c9ed220c1670'
    assert row['display_identifier'] == ''
