"""MY-RADAR-001A contract tests: classification, explainability, priority, discovery."""
from medradar.myradar import PersonalizationEngine, classify_event, personalize_event, build_feed, dedupe_events


def engine():
    return PersonalizationEngine()


def test_event_type_separation():
    e = engine()
    assert e.classify({'title': 'FDA 510(k) clearance K254196 for HARMONIC 1100', 'source_url': 'https://www.accessdata.fda.gov/x'})['event_type_ids'] == ['fda_510k_clearance']
    assert e.classify({'title': 'FDA PMA approval P230013 for EVOQUE', 'source_url': 'https://www.accessdata.fda.gov/x'})['event_type_ids'] == ['fda_pma_approval']
    assert e.classify({'title': 'De Novo DEN230078 classification'})['event_type_ids'] == ['fda_de_novo']
    assert e.classify({'title': 'Patent grant US123456 for catheter'})['event_type_ids'] == ['patent_grant']
    assert e.classify({'title': 'Patent application publication WO2026/12345 for catheter'})['event_type_ids'] == ['patent_publication']
    assert e.classify({'title': 'ClinicalTrials.gov record update NCT05696444', 'source_type': 'clinicaltrials', 'source_url': 'https://clinicaltrials.gov/study/NCT05696444'})['event_type_ids'] == ['clinical_trial_status_change']
    assert e.classify({'title': 'Primary endpoint met in randomized trial NCT05696444'})['event_type_ids'] == ['clinical_trial_results']
    assert e.classify({'title': 'FDA recalls catheter due to fracture'})['event_type_ids'] == ['product_recall']
    assert e.classify({'title': 'MAUDE adverse event report injury'})['event_type_ids'] == ['adverse_event_signal']
    assert e.classify({'title': 'CMS extends enrollment deadline', 'kind': 'approval'})['event_type_ids'] == ['regulatory_change_other']


def test_company_aliases_and_title_subject():
    e = engine()
    for title in ['飞利浦发布血氧算法', 'Royal Philips launches SpO2 monitor', 'Philips Healthcare updates MX850']:
        c = e.classify({'title': title})
        assert 'philips' in c['company_ids'], title
        assert c['company_match_types']['philips'] == 'direct'


def test_paper_mention_is_not_a_company_achievement():
    e = engine()
    c = e.classify({'title': 'Philips monitoring algorithm evaluated in a study', 'source_type': 'pubmed', 'source_url': 'https://pubmed.ncbi.nlm.nih.gov/1'})
    assert c['company_match_types'].get('philips') == 'mentioned_only'
    assert 'philips' not in c['company_ids']
    p = {'personalization_enabled': True, 'strict_company': True, 'company_ids': ['philips'], 'discovery_enabled': False}
    o = personalize_event(c, p, e.catalogs)
    assert o['is_personal'] is False
    assert '严格企业筛选' in (o['filtered_out_reason'] or '')


def test_parent_subsidiary_time_bounds():
    e = engine()
    after = e.personalize({'title': 'Covidien recalls surgical device', 'source_url': 'https://www.fda.gov/x', 'published_at': '2020-01-01'}, {'personalization_enabled': True, 'strict_company': True, 'company_ids': ['medtronic'], 'discovery_enabled': False})
    assert after['is_personal'] is True
    assert any(r['rule_type'] == 'company_related' for r in after['matched_rules'])
    before = e.personalize({'title': 'Covidien recalls surgical device', 'source_url': 'https://www.fda.gov/x', 'published_at': '2014-01-01'}, {'personalization_enabled': True, 'strict_company': True, 'company_ids': ['medtronic'], 'discovery_enabled': False})
    assert before['is_personal'] is False


def test_reasons_are_specific_and_not_boilerplate():
    e = engine()
    o = e.personalize({'title': 'Philips launches SpO2 PPG algorithm for low perfusion', 'summary': 'blood oxygen signal quality', 'source_url': 'https://www.philips.com/x', 'importance': 4}, {'personalization_enabled': True, 'strict_company': True, 'company_ids': ['philips'], 'domain_ids': ['patient_monitoring'], 'technology_ids': ['medical_sensors'], 'keywords': ['SpO2'], 'role_id': 'algorithm_engineer', 'discovery_enabled': False})
    assert o['is_personal'] is True
    assert any('飞利浦' in r for r in o['recommendation_reasons_zh'])
    assert any('患者监护' in r for r in o['recommendation_reasons_zh'])
    bad = ('值得关注', '具有重要意义', '可能带来行业变革', '建议持续关注', '存在较大研发价值')
    assert all(not any(b in r for b in bad) for r in o['recommendation_reasons_zh'])


def test_explicit_preferences_override_role_template():
    e = engine()
    ev = {'title': 'Paper reports diagnostic algorithm validation', 'source_type': 'pubmed', 'source_url': 'https://pubmed.ncbi.nlm.nih.gov/1'}
    role = {'personalization_enabled': True, 'strict_company': False, 'role_id': 'algorithm_engineer', 'domain_ids': ['medical_software_ai'], 'discovery_enabled': False}
    # algorithm engineer role marks paper_publication as priority; explicit normal must keep it normal
    p = dict(role, event_type_preferences={'paper_publication': 'normal'})
    o = e.personalize(ev, p)
    assert o['personal_priority']['level'] == 'normal'
    p2 = dict(role, event_type_preferences={'paper_publication': 'must_follow'})
    assert e.personalize(ev, p2)['personal_priority']['level'] == 'must_follow'
    p3 = dict(role, event_type_preferences={'paper_publication': 'not_interested'})
    assert e.personalize(ev, p3)['is_personal'] is False
    assert '不感兴趣' in e.personalize(ev, p3)['filtered_out_reason']


def test_strict_company_zero_result_and_no_pollution():
    e = engine()
    ev = {'title': 'Siemens Healthineers launches imaging platform', 'source_url': 'https://www.siemens-healthineers.com/x'}
    p = {'personalization_enabled': True, 'strict_company': True, 'company_ids': ['philips'], 'domain_ids': ['medical_imaging'], 'discovery_enabled': False}
    feed = e.feed([ev], p)
    assert feed['counts']['personal'] == 0 and feed['counts']['discovery'] == 0
    assert feed['personal'] == []


def test_discovery_is_separate_for_unwatched_company():
    e = engine()
    ev = {'title': 'Acme Health launches new PPG signal quality algorithm for low perfusion', 'summary': 'blood oxygen monitoring', 'source_url': 'https://acme.example/study', 'event_id': 'ev1'}
    p = {'personalization_enabled': True, 'strict_company': True, 'company_ids': ['philips'], 'domain_ids': ['patient_monitoring'], 'technology_ids': ['medical_sensors'], 'discovery_enabled': True}
    feed = e.feed([ev], p)
    assert feed['counts']['personal'] == 0
    assert feed['counts']['discovery'] == 1
    assert any('不进入严格企业关注列表' in r for r in feed['discovery'][0]['discovery_reasons_zh'])


def test_global_safety_alert_is_not_fake_personal_match():
    e = engine()
    ev = {'title': 'FDA recalls XYZ catheter due to fracture risk', 'source_url': 'https://www.fda.gov/x', 'importance': 5, 'event_id': 's1'}
    p = {'personalization_enabled': True, 'strict_company': True, 'company_ids': ['philips'], 'discovery_enabled': False}
    feed = e.feed([ev], p)
    assert feed['counts']['personal'] == 0
    assert feed['counts']['safety_alerts'] == 1
    assert '不代表个人关注命中' in feed['safety_alerts'][0]['global_safety_reason_zh']


def test_dedupe_and_personalization_off():
    e = engine()
    ev = [{'event_id': 'same', 'title': 'Philips launches monitor', 'importance': 4}, {'event_id': 'same', 'title': 'Philips launches monitor', 'importance': 4}]
    deduped, dup = dedupe_events(ev); assert len(deduped) == 1 and dup == 1
    off = build_feed(ev, {'personalization_enabled': False}, e.catalogs)
    assert off['mode'] == 'platform_default' and off['personal'] == [] and off['discovery'] == []
    assert off['counts']['deduped_events'] == 1


def test_provenance_inferred_company_domain_is_not_explicit():
    e = engine()
    c = e.classify({'title': 'Philips announces quarterly revenue', 'summary': 'financial results', 'source_url': 'https://www.philips.com/ir'})
    assert 'medical_imaging' not in c['explicit_domain_ids']
    inferred = [m for m in c['domain_matches'] if m.get('provenance') == 'inferred_from_company']
    assert inferred


def test_all_role_templates_and_taxonomy_counts():
    e = engine()
    assert len(e.catalogs.domains) == 20 and len(e.catalogs.roles) == 15 and len(e.catalogs.event_types) >= 30
    for role in e.catalogs.roles:
        assert role['default_domains'] and role['default_technologies'] and role['default_event_types']


def test_cjk_company_alias_not_matched_inside_longer_name():
    e = engine()
    c = e.classify({'title': '九强生物（300406）：关于取得医疗器械注册证书的公告', 'summary': '公司产品取得注册证'})
    assert 'johnson_johnson_medtech' not in c['company_ids']
    assert 'johnson_johnson' not in c['company_ids']
    c2 = e.classify({'title': '强生医疗科技发布新手术器械', 'summary': '强生医疗科技新品'})
    assert 'johnson_johnson_medtech' in c2['company_ids']


def test_financing_wins_over_trial_words_and_ansi_is_not_expansion():
    e = engine()
    assert e.classify({'title': 'Relief Cardiovascular raises $62M for heart failure clinical trials'})['event_type_ids'] == ['financing']
    assert e.classify({'title': 'Abbott, Dexcom face narrower than expected Medicare coverage expansion', 'kind': 'regulatory'})['event_type_ids'] == ['regulatory_change_other']


def test_generic_probe_and_pump_words_do_not_trigger_domains():
    e = engine()
    c = e.classify({'title': 'Disc X Discectomy Probe for spinal surgery', 'summary': 'discectomy instrument'})
    assert 'ultrasound_imaging' not in c['explicit_domain_ids']
    c2 = e.classify({'title': 'A pump for industrial use', 'summary': 'industrial machine'})
    assert 'infusion_life_support' not in c2['explicit_domain_ids']


def test_existing_company_register_is_merged_without_losing_time_bounds():
    e = engine()
    assert len(e.catalogs.companies) >= 60
    assert e.classify({'title': 'Penumbra launches new catheter'})['company_ids'] == ['penumbra']
    c = e.classify({'title': 'Covidien recalls surgical device', 'published_at': '2020-01-01'})
    assert c['company_ids'] == ['covidien']
    assert 'medtronic' not in c['company_ids']


def test_profile_validation_defaults_and_product_registry():
    from medradar.myradar import normalize_profile, default_profile, role_defaults, merge_profile, ProfileError
    e = engine()
    p = default_profile('algorithm_engineer', e.catalogs)
    assert p['role_id'] == 'algorithm_engineer' and p['company_ids'] == []
    rd = role_defaults('algorithm_engineer', e.catalogs)
    assert 'artificial_intelligence' in rd['default_technologies']
    p2 = normalize_profile({'profile_id':'u1','company_ids':['philips','philips'],'domain_ids':['patient_monitoring'],'technology_ids':['medical_sensors'],'event_type_preferences':{'paper_publication':'prioritize'}}, e.catalogs)
    assert p2['company_ids'] == ['philips']
    p3 = merge_profile(p2, {'event_type_preferences': {'paper_publication':'normal'}}, e.catalogs)
    assert p3['event_type_preferences']['paper_publication'] == 'normal'
    for bad in ({'company_ids':['not_a_company']}, {'domain_ids':['nope']}, {'event_type_preferences':{'nope':'prioritize'}}, {'event_type_preferences':{'paper_publication':'urgent'}}, {'role_id':'nope'}):
        try:
            normalize_profile(bad, e.catalogs); raise AssertionError('expected ProfileError')
        except ProfileError:
            pass
    c = e.classify({'title':'510(k) clearance K123 device', 'product_codes':['DRS']})
    assert c['product_codes'] == ['DRS']
    assert c['product_family_ids'] == ['mon_patient']
    assert c['product_family_matches'][0]['category'] == '患者监护'
    c2 = e.classify({'title':'device', 'product_code':'DPS'})
    assert c2['product_family_ids'] and c2['product_family_matches'][0]['catalog_name_zh'] == '心电图机'


def test_daily_adapter_and_product_family_profile():
    from medradar.myradar import daily_item_to_event, build_daily_feed
    e = engine()
    item = {'event_id':'daily-1','title':'飞利浦发布 SpO2 血氧监测算法','summary':'血氧 PPG 低灌注 signal quality','url':'https://www.philips.com/example','source':'news','published_raw':'2026-12-18','kind':'regulatory','importance':4,'entity':'飞利浦','product_codes':['DRS']}
    ev = daily_item_to_event(item)
    assert ev['source_type'] == 'news' and ev['company_names'] == ['飞利浦'] and ev['product_codes'] == ['DRS']
    prof = {'personalization_enabled':True,'strict_company':True,'company_ids':['philips'],'product_family_ids':['mon_patient'],'domain_ids':['patient_monitoring'],'keywords':['血氧'],'discovery_enabled':False}
    feed = build_daily_feed([item], prof, e.catalogs)
    assert feed['counts']['personal'] == 1
    out = feed['personal'][0]
    assert out['product_family_ids'] == ['mon_patient']
    assert any(r['rule_type'] == 'product_family' for r in out['matched_rules'])
    assert any('产品家族' in r for r in out['recommendation_reasons_zh'])


def test_daily_adapter_handles_duns_entity_and_missing_url():
    from medradar.myradar import daily_item_to_event
    ev = daily_item_to_event({'id':'x','title':'FDA 召回某器械','summary':'中文摘要','entity':'DUNS 002397347','importance':4})
    assert ev['company_names'] == ['DUNS 002397347']
    assert ev['source_type'] == 'other' and ev['product_codes'] == []


def test_profile_store_save_update_revision_and_audit(tmp_path):
    from medradar.myradar import ProfileStore, ProfileError
    e = engine(); store = ProfileStore(str(tmp_path / 'my_radar.db'), e.catalogs)
    try:
        saved = store.save({'profile_id':'u1','company_ids':['philips'],'domain_ids':['patient_monitoring'],'role_id':'algorithm_engineer'})
        assert saved['revision'] == 1 and saved['profile']['company_ids'] == ['philips']
        upd = store.save({'profile_id':'u1','company_ids':['philips','masimo']}, profile_id='u1', expected_revision=1)
        assert upd['revision'] == 2 and upd['profile']['company_ids'] == ['philips','masimo']
        try:
            store.save({'profile_id':'u1','company_ids':['philips']}, profile_id='u1', expected_revision=1); raise AssertionError('expected conflict')
        except ProfileError:
            pass
        try:
            store.save({'company_ids':['typo_company']}, profile_id='u2'); raise AssertionError('expected unknown company')
        except ProfileError:
            pass
        assert store.get('u2') is None
        trail = store.audit_trail('u1')
        assert [x['action'] for x in trail] == ['profile.create','profile.update']
        assert store.delete('u1') is True and store.get('u1') is None
    finally:
        store.close()


def test_service_end_to_end_profile_save_feed_update_and_frontend_view(tmp_path):
    from medradar.myradar import MyRadarService, ProfileStore, ProfileError
    e = engine(); store = ProfileStore(str(tmp_path / 'my_radar.db'), e.catalogs); svc = MyRadarService(e.catalogs, store)
    items = [
        {'event_id':'d1','title':'飞利浦发布 SpO2 血氧监测算法','summary':'血氧 PPG 低灌注 signal quality','url':'https://www.philips.com/a','source':'news','published_raw':'2026-12-18','kind':'regulatory','importance':4,'entity':'飞利浦'},
        {'event_id':'d2','title':'西门子医疗发布 MRI 新平台','summary':'磁共振成像','url':'https://www.siemens-healthineers.com/b','source':'news','published_raw':'2026-12-18','kind':'other','importance':3,'entity':'西门子医疗'},
    ]
    saved = svc.save_profile({'profile_id':'u1','company_ids':['philips'],'domain_ids':['patient_monitoring'],'keywords':['血氧'],'role_id':'algorithm_engineer','discovery_enabled':False})
    assert saved['revision'] == 1
    feed = svc.feed('u1', items)
    assert feed['counts']['personal'] == 1 and feed['personal'][0]['event_id'] == 'd1'
    view = svc.frontend_view(feed)
    assert view['personal'] and view['discovery'] == [] and view['counts']['personal'] == 1
    upd = svc.save_profile({'profile_id':'u1','company_ids':['philips'],'domain_ids':['patient_monitoring'],'keywords':['血氧']}, profile_id='u1', expected_revision=1)
    assert upd['revision'] == 2
    assert svc.preview({'company_ids':['philips'],'keywords':['血氧']}, items)['counts']['personal'] == 1
    try:
        svc.feed('missing', items); raise AssertionError('expected ProfileError')
    except ProfileError:
        pass
    default_feed = svc.feed('missing', items, allow_default=True)
    assert default_feed['profile_source'] == 'default'
    off = svc.preview({'personalization_enabled':False}, items)
    assert off['mode'] == 'platform_default' and off['personal'] == []
    store.close()


def test_service_rejects_unknown_profile_fields(tmp_path):
    from medradar.myradar import MyRadarService, ProfileStore, ProfileError
    e = engine(); store = ProfileStore(str(tmp_path / 'my_radar.db'), e.catalogs); svc = MyRadarService(e.catalogs, store)
    try:
        svc.save_profile({'profile_id':'u2','company_ids':['typo_company']}); raise AssertionError('expected ProfileError')
    except ProfileError:
        pass
    assert svc.get_profile('u2') is None
    store.close()


def test_daily_adapter_uses_production_json_fields():
    from medradar.myradar import daily_item_to_event, build_daily_feed
    e = engine()
    item = {'event_id':'prod-1','title':'FDA 召回：Brainlab SE — Navigation SW','company':'Brainlab SE','entity_name':'BRAINLAB SE','entity_duns':'314482980','product_code':'HAW','url':'https://www.accessdata.fda.gov/x','source':'FDA 召回','published_raw':'2026-12-18','kind':'regulatory','importance':4,'sources':[{'name':'FDA 召回','url':'https://www.accessdata.fda.gov/x'}],'analysis':'神经导航软件召回','unknown':'召回原因截断','repeat_of':'prev-id','entity_context':{'devices':911},'product_code_context':'code ctx'}
    ev = daily_item_to_event(item)
    assert ev['company_names'] == ['Brainlab SE']
    assert ev['product_codes'] == ['HAW'] and ev['repeat_of'] == 'prev-id'
    assert ev['source_type'] == 'fda' and ev['original_unknown'] == '召回原因截断'
    assert ev['entity_context'] == {'devices':911} and ev['product_code_context'] == 'code ctx'
    c = e.classify(ev)
    assert c['product_codes'] == ['HAW']
    assert any('原 daily 未披露' in u for u in c['unknowns'])
    assert c['source_kind'] is None and c['repeat_of'] == 'prev-id'
    prof = {'personalization_enabled':True,'strict_company':True,'company_ids':['brainlab_se'] if 'brainlab_se' in e.catalogs.by_company else [],'discovery_enabled':False}
    # product code family must resolve even without a curated company entry
    assert c['product_family_matches'][0]['resolved'] is True


def test_daily_adapter_prefers_company_over_entity_name():
    from medradar.myradar import daily_item_to_event
    ev = daily_item_to_event({'id':'p2','title':'x','company':'B Braun Medical Inc','entity_name':'PATHWAY','entity_duns':'080312381','url':'https://fda.gov/x'})
    assert ev['company_names'] == ['B Braun Medical Inc']


def test_observed_daily_companies_are_canonical_without_institution_pollution():
    e = engine()
    assert len(e.catalogs.companies) >= 100
    assert e.classify({'title': '九强生物（300406）：关于取得医疗器械注册证书的公告'})['company_ids'] == ['jiuqiang_biotech']
    assert e.classify({'title': '微創醫療发佈新产品'})['company_ids'] == ['microport']
    assert e.classify({'title': 'Shanghai United Imaging Healthcare Co., Ltd. 获 510(k) 清关'})['company_ids'] == ['united_imaging']
    assert e.classify({'title': 'Yale University study on PTSD'})['company_ids'] == []


def test_001b_prefs_compatibility_mapping():
    from medradar.myradar import prefs_001b_to_profile, profile_to_prefs_001b
    e = engine()
    prefs = {'schema_version':1,'selected_company_ids':['mindray','philips','fresenius','asahi_int_ecc','venus_medtech','peijia'],'selected_products':['MX850'],'selected_domains':['patient_monitoring','respiratory_anesthesia'],'selected_technologies':['spo2','pfa'],'selected_keywords':['血氧'],'selected_event_types':['recall','regulatory_approval'],'priority_rules':{'recall':'must','patent':'ignore'},'role_template':'regulatory','radar_discovery_disabled':True}
    profile, warns = prefs_001b_to_profile(prefs, e.catalogs)
    assert set(['mindray','philips','fresenius_medical_care','asahi_int_ecc','venus_medtech','peijia']) <= set(profile['company_ids'])
    assert 'patient_monitoring' in profile['domain_ids'] and 'respiratory_support' in profile['domain_ids']
    assert 'signal_quality' in profile['technology_ids'] and 'electrode_technology' in profile['technology_ids']
    assert profile['event_type_preferences']['product_recall'] == 'must_follow'
    assert profile['event_type_preferences']['patent_publication'] == 'not_interested'
    assert profile['event_type_preferences']['regulatory_clearance_other'] == 'prioritize'
    assert profile['role_id'] == 'regulatory_affairs' and profile['discovery_enabled'] is False
    assert '血氧' in profile['keywords'] and 'MX850' in profile['keywords']
    back, w2 = profile_to_prefs_001b({'company_ids':['philips','fresenius_medical_care'],'domain_ids':['patient_monitoring','respiratory_support'],'technology_ids':['signal_quality'],'event_type_preferences':{'product_recall':'must_follow','paper_publication':'not_interested'},'keywords':['血氧'],'discovery_enabled':False}, e.catalogs)
    assert 'philips' in back['selected_company_ids'] and 'fresenius' in back['selected_company_ids']
    assert 'patient_monitoring' in back['selected_domains'] and 'spo2' in back['selected_technologies']
    assert back['priority_rules']['product_recall'] == 'must' and back['priority_rules']['paper_publication'] == 'ignore'
    assert back['radar_discovery_disabled'] is True


def test_001b_current_canonical_prefs_compat():
    from medradar.myradar import prefs_001b_to_profile, profile_to_prefs_001b
    e = engine()
    prefs = {'schema_version':1,'selected_company_ids':['philips','jiuqiang_biotech','edwards','fresenius','united_imaging'],'selected_products':[],'selected_domains':['medical_imaging','surgical_robotics','patient_monitoring'],'selected_technologies':['spo2','surgical_robotics__robotic_platform'],'selected_keywords':['影像'],'selected_event_types':['fda_510k_clearance','clinical_trial_results'],'priority_rules':{'product_recall':'must','clinical_trial_results':'high'},'role_template':'algorithm_engineer','radar_discovery_disabled':False}
    p, warns = prefs_001b_to_profile(prefs, e.catalogs)
    assert set(['philips','jiuqiang_biotech','edwards_lifesciences','fresenius_medical_care','united_imaging']) <= set(p['company_ids'])
    assert 'medical_imaging' in p['domain_ids'] and 'surgical_robotics' in p['domain_ids'] and 'patient_monitoring' in p['domain_ids']
    assert 'signal_quality' in p['technology_ids']
    assert p['event_type_preferences']['fda_510k_clearance'] == 'prioritize'
    assert p['event_type_preferences']['clinical_trial_results'] == 'prioritize'
    assert p['event_type_preferences']['product_recall'] == 'must_follow'
    assert p['role_id'] == 'algorithm_engineer'
    assert any('mapped to parent domain' in w for w in warns)
    back, w2 = profile_to_prefs_001b(p, e.catalogs)
    assert 'medical_imaging' in back['selected_domains'] and 'patient_monitoring' in back['selected_domains']
    assert 'edwards' in back['selected_company_ids'] and 'fresenius' in back['selected_company_ids'] and 'jiuqiang_biotech' in back['selected_company_ids']
    assert back['priority_rules']['product_recall'] == 'must'
    assert back['role_template'] == 'algorithm_engineer'
    assert 'clinical_trial_results' in back['selected_event_types']


def test_ignored_event_ids_excludes_personal_but_not_global_safety():
    from medradar.myradar import build_feed, normalize_profile, prefs_001b_to_profile, profile_to_prefs_001b
    e = engine()
    items = [
        {'event_id':'s1','title':'FDA 召回：某患者监护仪安全警告','summary':'产品召回 安全警告','url':'https://fda.gov/a','source':'FDA 召回','kind':'regulatory','importance':5,'company':'Philips','published_raw':'2026-12-18'},
        {'event_id':'s2','title':'Philips 发布 SpO2 血氧监测算法','summary':'血氧 PPG','url':'https://philips.com/b','source':'news','kind':'other','importance':3,'company':'飞利浦','published_raw':'2026-12-18'},
    ]
    p = normalize_profile({'company_ids':['philips'],'domain_ids':['patient_monitoring'],'keywords':['血氧','召回'],'ignored_event_ids':['s1','s2'],'discovery_enabled':False}, e.catalogs)
    assert p['ignored_event_ids'] == ['s1','s2']
    f = build_feed(items, p, e.catalogs)
    assert f['counts']['personal'] == 0 and f['counts']['discovery'] == 0
    assert {x['event_id'] for x in f['excluded']} == {'s1','s2'}
    assert [x['event_id'] for x in f['safety_alerts']] == ['s1']
    prefs = {'schema_version':1,'selected_company_ids':['philips'],'ignored_event_ids':['s1'],'radar_discovery_disabled':False}
    pp, w = prefs_001b_to_profile(prefs, e.catalogs)
    assert pp['ignored_event_ids'] == ['s1']
    back, w2 = profile_to_prefs_001b(pp, e.catalogs)
    assert back['ignored_event_ids'] == ['s1']


def test_nmpa_registration_approval_vs_change():
    e = engine()
    assert e.classify({'title':'九强生物（300406）：关于取得医疗器械注册证书的公告','summary':'公司产品取得注册证'})['event_type_ids'] == ['regulatory_clearance_other']
    assert e.classify({'title':'康泰医学（300869）：关于公司医疗器械注册证变更的公告'})['event_type_ids'] == ['regulatory_change_other']
    assert e.classify({'title':'阳普医疗（300030）：关于全资子公司医疗器械产品完成延续注册的公告'})['event_type_ids'] == ['regulatory_change_other']
    assert e.classify({'title':'维力医疗关于公司产品获得二类医疗器械注册证的公告'})['event_type_ids'] == ['regulatory_clearance_other']
    assert e.classify({'title':'CMS extends enrollment deadline','kind':'approval'})['event_type_ids'] == ['regulatory_change_other']


def test_audit_v2_false_positive_fixes():
    e = engine()
    # domain generic terms must not mislabel unrelated devices
    c1 = e.classify({'title':'B.Braun Medical, Inc. 获 510(k) 清关：Infusomat® Volumetric Infusion Pump Administration Sets','summary':'贝朗容积输液泵管路获 510(k) 清关'})
    assert 'ultrasound_imaging' not in c1['explicit_domain_ids'] and 'infusion_life_support' in c1['explicit_domain_ids']
    c2 = e.classify({'title':'FDA 早期警示：Outset Medical Issues Correction for Tablo Hemodialysis System Console','summary':'FDA警示Outset对Tablo透析控制台进行更正'})
    assert 'surgical_robotics' not in c2['explicit_domain_ids']
    c3 = e.classify({'title':'FDA 召回：VANTIVE US HEALTHCARE LLC — PrisMax V2-US, Hemodialysis Delivery System','summary':'Vantive 召回 PrisMax V2 透析系统'})
    assert 'cardiovascular_intervention' not in c3['explicit_domain_ids']
    c4 = e.classify({'title':'Feasibility, Repeatability and Agreement of the ORBIT 3D Body Scanner','summary':'验证ORBIT三维体表扫描仪测量一致性'})
    assert 'ultrasound_imaging' not in c4['explicit_domain_ids']
    # SPAC name containing Acquisition must not be an acquisition event
    c5 = e.classify({'title':'Target Global Acquisition I Corp. 提交 8-K（重大事项）','kind':'other','summary':'Target Global Acquisition I提交8-K披露重大事项'})
    assert c5['event_type_ids'][0] == 'financial_report'
    # observational Outcomes title is not a trial result
    c6 = e.classify({'title':'Clinical Outcomes and Parental Satisfaction of Zirconia Crowns','kind':'trial','summary':'clinical study'})
    assert c6['event_type_ids'][0] != 'clinical_trial_results'
    # MHRA safety warning is safety_alert
    c7 = e.classify({'title':'MHRA：Do not use heated or frozen tummy belts for baby colic: risk of serious burns','kind':'regulatory','summary':'MHRA警告勿用加热或冷冻婴儿腹带以防火伤'})
    assert c7['event_type_ids'][0] == 'safety_alert'
    # companies: Edwards and Yuwell observed names
    assert e.classify({'title':'Edwards recalls Ecliptis left atrial appendage device'})['company_ids'] == ['edwards_lifesciences']
    assert e.classify({'title':'鱼跃医疗（002223）：关于指环式脉搏血氧仪取得医疗器械注册证的公告'})['company_ids'] == ['yuwell']


def test_adverse_event_high_importance_enters_safety_lane_and_recall_survives_not_interested():
    from medradar.myradar import build_feed
    e = engine()
    items = [
        {'event_id':'a1','title':'FDA adverse event report: serious injury after device malfunction','summary':'MAUDE adverse event malfunction injury report','url':'https://fda.gov/a','source':'FDA','kind':'regulatory','importance':4,'company':'Philips','published_raw':'2026-12-18'},
        {'event_id':'a2','title':'FDA 召回：某输液泵召回','summary':'产品召回','url':'https://fda.gov/b','source':'FDA 召回','kind':'regulatory','importance':5,'company':'Philips','published_raw':'2026-12-18'},
        {'event_id':'a3','title':'FDA adverse event report minor malfunction','summary':'MAUDE malfunction','url':'https://fda.gov/c','source':'FDA','kind':'regulatory','importance':2,'company':'Philips','published_raw':'2026-12-18'},
    ]
    c1 = e.classify(items[0]); assert c1['event_type_ids'][0] == 'adverse_event_signal'
    p = {'company_ids':['philips'],'event_type_preferences':{'product_recall':'not_interested','adverse_event_signal':'not_interested'},'discovery_enabled':False}
    f = build_feed(items, p, e.catalogs)
    assert f['counts']['personal'] == 0
    assert {x['event_id'] for x in f['safety_alerts']} == {'a1','a2'}
    assert all(x.get('global_safety') is True for x in f['safety_alerts'])


def test_company_alias_match_prefers_structured_or_title_over_body():
    e = engine()
    c = e.classify({'title':'微創醫療：(1)額外復牌指引 (2)委任獨立法證調查員','summary':'微创医疗发布复牌进展更新','company_names':['微創醫療'],'source_type':'hkex'})
    assert 'microport' in c['company_ids']
    m = next(x for x in c['company_matches'] if x['canonical_company_id']=='microport')
    assert m['match_type'] == 'direct' and m['confidence'] >= 0.78
    c2 = e.classify({'title':'微創醫療：公告','summary':'微创医疗','company_names':[]})
    assert 'microport' in c2['company_ids']


def test_structured_company_names_trigger_alias_match():
    e = engine()
    c1 = e.classify({'title':'Relationship Between Visuo-Postural Behavior and Myopia Progression','summary':'','company_names':['Essilor International'],'source_type':'clinicaltrials','kind':'clinical'})
    assert 'essilor' in c1['company_ids']
    c2 = e.classify({'title':'Ultrasonic Generator study','summary':'','company_names':['Shanghai TENDFO Medical Technology Co., Ltd.'],'kind':'clinical'})
    assert 'shanghai_tendfo' in c2['company_ids']
    c3 = e.classify({'title':'FDA 510(k) clearance: Infusomat','summary':'','company_names':['B.Braun Medical, Inc.'],'kind':'clearance'})
    assert 'b_braun' in c3['company_ids']


def test_added_commercial_companies_cover_production():
    e = engine()
    assert len(e.catalogs.companies) >= 150
    assert e.classify({'title':'Senseonics Eversense 365 CGM clearance','company_names':['Senseonics, Incorporated']})['company_ids'] == ['senseonics']
    assert e.classify({'title':'Brainlab navigation software recall','company_names':['Brainlab SE']})['company_ids'] == ['brainlab']
    assert e.classify({'title':'Coloplast product launch','company_names':['Coloplast A/S']})['company_ids'] == ['coloplast']
    assert e.classify({'title':'凯普生物（300639）：关于全资子公司取得医疗器械注册证书的公告'})['company_ids'] == ['kaipu_biotech']
    assert e.classify({'title':'Cairo University study','company_names':['Cairo University']})['company_ids'] == []


def test_generic_medtech_entity_does_not_match_company_alias():
    from medradar.myradar import load_catalogs, classify_event
    from medradar.myradar.daily_adapter import daily_item_to_event
    item = {"event_id": "generic-medtech-1", "title": "J&J’s Tim Schmid to step down as chair of medtech", "summary": "强生医疗科技主席Tim Schmid将卸任退休", "entity_name": "MEDTECH", "entity_duns": "264502977", "source": "MedTech Dive", "kind": "news"}
    cl = classify_event(daily_item_to_event(item), load_catalogs())
    assert 'venus_medtech' not in (cl.get('company_ids') or [])
    assert 'johnson_johnson_medtech' in (cl.get('company_ids') or [])
