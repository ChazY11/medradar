# -*- coding: utf-8 -*-
import re
from medradar.radar import flagship_pages as F

def test_farawave_first_screen_chinese_specs_and_anchor_unhide():
    data = F._load('FARAWAVE-01')
    html = F.product_html(data)
    for needle in ('最值得先看的五个发现', 'fp-hero-grid', '31 mm', '12F（约 4.0 mm）', '20 个电极（每瓣 4 个，共 5 瓣）', '兼容导丝直径 0.035 英寸；最小长度 180 厘米', '原始文件直达', 'farawave-31mm-flower.jpg', 'A · 产品概览', 'B · 技术与结构', 'D · 临床与上市后风险', 'F · 原始证据库', '电极系统', 'A · 产品概览', 'B · 技术与结构', 'D · 临床与上市后风险', 'F · 原始证据库', '电极系统'):
        assert needle in html, needle
    assert "if(t.classList && t.classList.contains('fp-section') && t.hidden){ setDepth('all'); break; }" in html
    assert 'data.get("title_zh")' not in html


def test_flagship_003_glossary_and_rd_insights():
    data=F._load('FARAWAVE-01')
    html=F.product_html(data)
    for needle in ('脉冲电场消融（Pulsed Field Ablation，PFA）','不可逆电穿孔（Irreversible Electroporation，IRE）','上市前批准（Premarket Approval，PMA）','安全性与有效性数据摘要（Summary of Safety and Effectiveness Data，SSED）','研发启示：从公开证据到可验证工程判断','电极环潜在裂纹','术语与证据等级'):
        assert needle in html, needle


def test_round50_model_scope_and_parameter_english_names():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('型号与对象区分','同家族 35 mm：另一型号','FARAWAVE NAV：系统家族成员','系统级证据 ≠ 单型号证据','Electrode count','Catheter shaft outer diameter','核实日期'):
        assert needle in html, needle


def test_round52_hero_image_preload_attributes():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'rel="preload"' in html and 'fetchpriority="high"' in html
    assert 'width="1302" height="1302"' in html


def test_round54_parameter_filter_and_original_buttons():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'data-speccat' in html and 'fp-spec-count' in html
    assert '打开原始文件 S04' in html and '打开原始文件 S05' in html


def test_round55_chinese_summaries_for_premarket_trials_recall():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('公开审评摘要中的工程验证（中文解读）','ADVENT 关键性随机对照研究（中文解读）','ADVANTAGE AF 临床研究 Phase 1（中文解读）','召回中文解读：Z-2278-2025','远端电极环出现裂纹'):
        assert needle in html, needle


def test_round57_chinese_competitor_table():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('竞争产品中文对比','美敦力 PulseSelect','雅培 Volt PFA','PAF 100/150（66.7%）','PAF 81.1%（95% CI 74.3–86.3）','不能直接横向比较'):
        assert needle in html, needle


def test_round58_chinese_literature_and_patents():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('论文中文解读：PMID 40412875','专利中文解读：WO2018201037A1','专利中文解读：US10172673B2','五瓣式 Farawave','候选相关'):
        assert needle in html, needle


def test_round59_chinese_components_and_principle():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('FARAWAVE 脉冲电场消融导管（31 mm，M004PF41M401）','FARASTAR 脉冲电场消融发生器','FARAWAVE 的 5 条 spline 篮状/花瓣结构将 20 个电极贴靠肺静脉前庭组织','脉冲波形电压、脉宽、脉冲间隔、总脉冲数与能量设置'):
        assert needle in html, needle


def test_round60_all_sources_have_chinese_summary():
    data=F._load('FARAWAVE-01'); html=F.product_html(data)
    assert len(F.SOURCE_CN) == len(data.get('sources') or []) == 29
    for need in ('FARAWAVE 官方产品页：产品定位','FDA SSED 审评摘要（P230030B）','FDA P2386'):
        pass
    assert 'FDA SSED 审评摘要（P230030B）' in html and '五瓣式 Farawave PFA 导管与工具综述' in html


def test_round62_role_action_checklists():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('研发工程师行动清单','注册工程师行动清单','质量工程师行动清单','产品经理 / 战略负责人行动清单','31MM 862 条（故障 602、伤害 248、死亡 12）','团队行动清单'):
        assert needle in html, needle


def test_round63_chinese_identity_and_timeline():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('Farapulse, Inc.（波士顿科学）','FARAWAVE 1.0 脉冲电场消融导管','标签与适应证扩展：症状性持续性 AF','部分批次导管远端电极环潜在裂纹','ADVENT 关键性随机对照研究（FARAPULSE 系统 vs 热消融）'):
        assert needle in html, needle


def test_round65_evidence_return_to_claim_and_hash_details():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'data-back-claim' in html and '返回上一结论' in html
    assert 'openHashDetails' in html and 'hashchange' in html


def test_round66_nested_anchor_reveals_hidden_section():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert "classList.contains('fp-section')" in html
    assert 'parentElement' in html


def test_round68_section_share_and_mode_persistence():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'data-share' in html and '复制本节链接' in html
    assert "u.searchParams.set('mode'" in html
    assert "new URLSearchParams(location.search).get('mode')" in html


def test_round69_expand_all_evidence_controls():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'fp-open-all-details' in html and 'fp-close-all-details' in html
    assert '展开全部证据' in html and '收起全部证据' in html


def test_round70_raw_english_records_collapsed():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('查看原始英文验证记录（FDA SSED/审评字段）','查看原始英文竞品记录与证据链接'):
        assert needle in html, needle


def test_round72_src_link_records_parent_section():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert "h.indexOf('#src-')===0" in html and "closest('.fp-section')" in html


def test_round74_hero_official_image_switcher():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'data-heroimg' in html and 'fp-hero-thumbs' in html
    assert 'farawave-31mm-flower.jpg' in html and 'farawave-31mm-basket-angle.jpg' in html
    assert 'id="fp-hero-img"' in html


def test_round76_farawave_chinese_share_metadata():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('<meta name="description" content="波士顿科学 FARAWAVE 1.0 31 mm 脉冲电场消融导管', '<meta property="og:title"', '<meta property="og:description"', '<meta property="og:type" content="article">'):
        assert needle in html, needle


def test_round77_og_image_and_canonical():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('<meta property="og:image" content="https://medradar.icu/flagship/assets/farawave-31mm-flower.jpg">', '<meta property="og:url" content="https://medradar.icu/flagship/farawave-31mm">', '<link rel="canonical" href="https://medradar.icu/flagship/farawave-31mm">'):
        assert needle in html, needle


def test_round78_inactive_hero_thumb_button_contrast():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '.fp-hero-thumbs button[aria-pressed="false"]{background:#fff;color:var(--fp-accent)}' in html
    assert 'background:#fff;color:var(--fp-accent)' in html


def test_round80_reading_presets_include_core_specs():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert "brief:['fp-overview','fp-scope','fp-indications','fp-faq','fp-specs','fp-postmarket','fp-origdocs']" in html
    assert "'fp-system','fp-principle'" in html and "'fp-competitors','fp-insights'" in html and "'fp-page-loc','fp-evidence'" in html


def test_round82_raw_english_trials_collapsed():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '查看原始英文临床试验记录' in html


def test_round83_raw_english_literature_patents_collapsed():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '查看原始英文论文与专利记录' in html
    assert '打开专利原件' in html and 'PMID 40412875' in html


def test_round84_official_flower_callout_image():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'farawave-flower-callout-official.png' in html
    assert '官方产品页结构渲染图' in html


def test_round86_mobile_follow_bar_compaction_css():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '.card.mr-product-follow{padding:8px 10px!important' in html
    assert '.card.mr-product-follow>span:not(.mr-product-follow-note){display:none}' in html


def test_round89_floating_back_to_top():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'fp-back-top' in html and '返回页面顶部' in html
    assert 'window.scrollY>500' in html


def test_round90_back_to_top_binds_after_dom_ready():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'function _initBackTop' in html and "document.addEventListener('DOMContentLoaded', _initBackTop)" in html


def test_round92_evidence_center_search():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'fp-src-search' in html and '搜索证据' in html
    assert 'el.textContent' in html and "_evcat" in html


def test_round94_evidence_grade_summary():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '证据总览' in html and '共 29 条来源' in html and 'A 级' in html


def test_round95_evidence_empty_state():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'fp-src-empty' in html and '未找到匹配的证据' in html


def test_round96_active_sidebar_section_highlight():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'IntersectionObserver' in html and ".fp-side a.active" in html


def test_round97_clear_evidence_search():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'fp-src-clear' in html and '清空搜索' in html


def test_round98_publication_quality_gate():
    ok, missing = F._quality_gate(F._load('FARAWAVE-01'))
    assert ok and not missing
    ok2, missing2 = F._quality_gate(F._load('02-MICRA-AV2'))
    assert not ok2 and len(missing2) > 0
    assert 'micra-av2' in F._SLUGS and F._SLUGS['micra-av2'] == '02-MICRA-AV2'


def test_round99_click_official_image_to_enlarge():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '.fp-photo img{cursor:zoom-in}' in html
    assert 'window.open(img.currentSrc||img.src' in html


def test_round102_engineer_faq_section():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('研发速答','工程师常问：6 个问题快速看懂','31 mm、35 mm 和 FARAWAVE NAV 有什么区别？','ADVENT 和 ADVANTAGE AF 有什么不同？','召回 Z-2278-2025 是什么问题？'):
        assert needle in html, needle


def test_round104_copy_evidence_citation():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'data-copy-src' in html and '复制引用' in html
    assert 'b.dataset.copySrc' in html and 'b.dataset.copyUrl' in html


def test_round106_hero_evidence_freshness_line():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '证据截止 2026-12-19' in html and '29 条原始来源' in html and '中文为辅助翻译' in html


def test_round107_evidence_category_button_counts():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '全部（29）' in html
    for cat in ('监管（','临床（','论文（','专利（','安全（','企业/其他（'):
        assert cat in html, cat


def test_round108_parameter_search():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'fp-spec-search' in html and '搜索参数' in html and "spq.addEventListener('input'" in html


def test_round109_parameter_search_clear_and_empty():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'fp-spec-clear' in html and '清空参数搜索' in html
    assert 'fp-spec-empty' in html and '未找到匹配的参数' in html


def test_round110_copy_all_source_citations():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'fp-copy-all-src' in html and '复制全部来源' in html
    assert "lines.join('\\n')" in html


def test_round114_china_implications_section():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('中国研发启示','中国研发、注册与质量启示','以可调弯鞘+双形态（basket/flower）覆盖不同肺静脉前庭解剖为系统设计参考','不构成法规或商业建议'):
        assert needle in html, needle


def test_round116_parameter_rows_show_evidence_grade():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '查看证据 · 等级' in html


def test_round117_print_friendly_page():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '打印本页' in html and '@media print' in html
    assert 'window.print()' in html and '.fp-section[hidden]{display:block!important}' in html


def test_round118_copy_visible_parameter_table():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'fp-copy-specs' in html and '复制参数表' in html
    assert '分类/参数\t公开值与解释\t适用范围/条件' in html


def test_round119_faq_and_medicaldevice_jsonld():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'application/ld+json' in html and 'FAQPage' in html and 'MedicalDevice' in html
    assert 'FARAWAVE 1.0 31 mm 脉冲电场消融导管' in html


def test_round122_skip_link_and_main_landmark():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'class="fp-skip"' in html and 'href="#fp-main"' in html
    assert 'id="fp-main"' in html and 'aria-label="本页目录"' in html


def test_round123_chinese_generation_timeline():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('FARAWAVE 1.0（31/35 mm）','当前目标产品代际（31/35 mm）','PMA 补充 S003/S007 中列为额外系统组件','无原始文件支持时不称为目标导管的直接前代/后代'):
        assert needle in html, needle


def test_round124_chinese_maude_event_types_and_caveat():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('故障（Malfunction）602','伤害（Injury）248','死亡（Death）12','不是单一型号计数（查询日期 2026-12-19）'):
        assert needle in html, needle


def test_round127_all_internal_anchors_resolve():
    html=F.product_html(F._load('FARAWAVE-01'))
    ids=set(re.findall(r'\sid="([^"]+)"', html))
    targets=set(re.findall(r'href="#([^"]+)"', html))
    missing=sorted(t for t in targets if t not in ids)
    assert not missing, missing


def test_round128_mobile_toc_closes_after_navigation():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert "querySelectorAll('.fp-mobile-toc a')" in html
    assert "a.closest('details')" in html


def test_round129_reading_progress_bar():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert "id='fp-progress'" in html and 'scrollHeight' in html and 'window.scrollY' in html


def test_round130_progress_bar_hidden_in_print_and_live_counts():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '@media print{#fp-progress{display:none!important}}' in html
    assert html.count('aria-live="polite"') >= 2


def test_round131_materials_and_bom_boundary():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('材料与公开 BOM 边界','含钴（CAS 7440-48-4，IFU）','不透射线标记与不透射线头端（IFU）','单根无菌导管；环氧乙烷（ETO）灭菌（IFU/UDI）','一次性使用（IFU/UDI）','完整物料清单（BOM）'):
        assert needle in html, needle


def test_round133_active_toc_aria_current():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert "a.setAttribute('aria-current','true')" in html
    assert "a.removeAttribute('aria-current')" in html


def test_round139_hero_shows_evidence_grade_counts():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '条原始来源（A 级' in html and 'B 级' in html and 'C 级' in html
    assert '每条来源附中文摘要与原文链接' in html


def test_round140_commercial_information_boundary():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('商业化、收入与市场信息核验边界','收入/市场份额','医院采购价格明细','Farapulse 被波士顿科学收购的日期与对价','部分核验；SEC EDGAR 与投资者材料待查'):
        assert needle in html, needle


def test_round142_parameter_category_counts():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert '全部（15）' in html
    assert '电极系统（' in html


def test_round144_chinese_fda_indications_boundary():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('适应症与标签边界','2024-01-30 获 PMA P230030 批准','后续标签扩展（持续性 AF）','发作持续时间','≥ 1 年','不把原始 PAF 适应证扩大到所有持续性 AF'):
        assert needle in html, needle


def test_round147_print_opens_and_restores_details():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert "addEventListener('beforeprint'" in html and "addEventListener('afterprint'" in html
    assert 'd.open=true' in html and '_closedBeforePrint' in html


def test_round149_restore_scroll_on_reload_without_hash():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'fp-scroll-y' in html and "addEventListener('beforeunload'" in html
    assert "_nav.type==='reload'" in html and 'sessionStorage' in html


def test_round152_breadcrumb_navigation():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'class="fp-crumb"' in html and 'href="/flagship"' in html
    assert 'FARAWAVE 1.0 31 mm' in html


def test_round153_hero_official_product_page_link():
    d=F._load('FARAWAVE-01'); html=F.product_html(d)
    assert '官方产品页 ↗' in html
    s01=next(s for s in d['sources'] if s.get('id')=='S01')
    assert s01['url'] in html


def test_round161_maude_year_and_problem_distribution():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('年度分布','2024：662','主要问题（Top 6）','未识别设备或使用问题的不良事件（473）','装置嵌顿（469）','不应直接归因于器械故障'):
        assert needle in html, needle


def test_round163_maude_narrative_keyword_counts():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('叙述关键词初筛（31 mm 品牌词）','心包填塞相关词（30）','穿孔相关词（22）','单条叙述可命中多个关键词','可与召回 Z-2278-2025 电极环问题交叉参考'):
        assert needle in html, needle


def test_round166_ifu_safety_and_age_boundary():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('IFU 禁忌/警告与高龄边界','活动性全身感染','导管必须穿过的机械人工心脏瓣膜','仅由受过培训的医生在设备齐全的电生理实验室实施','原始 PAF IFU 提示 &gt;75 岁患者安全/有效性数据有限','SSED 未报告 &gt;75 岁亚组有效性/安全性结果','ADVANTAGE AF Phase 1：入组 355 例、治疗 260 例','不得与原始 PAF IFU 混用'):
        assert needle in html, needle


def test_round168_s007_label_changes_and_conflict_resolution():
    html=F.product_html(F._load('FARAWAVE-01'))
    for needle in ('S007 标签变化（相对 P230030C）','标签口径冲突处理','适应证新增 LAPW','SSED 页脚一度显示 P240030','IFU 标称 12F','13.1 Fr','P230030S007D'):
        assert needle in html, needle


def test_round172_all_sources_have_evidence_grade():
    d=F._load('FARAWAVE-01')
    assert all(s.get('evidence_grade') for s in d['sources'])
    s29=next(s for s in d['sources'] if s.get('id')=='S29')
    assert s29['evidence_grade']=='B' and s29['type']=='patent_candidate'


def test_round174_internal_source_url_not_exposed():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'internal:///' not in html and '/srv/medradar' not in html
    assert '内部数据库（非公开，不提供外链）' in html
    assert 'MedRadar 内部数据库（非公开）' in html
    assert '种子核验 + 自动化复核' in html
    assert 'flagship/farawave-31mm#src-S12' in html


def test_round176_s12_chinese_internal_title():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'radar.db' not in html
    assert 'MedRadar 内部数据库记录（FARAWAVE / FARAPULSE / P230030 事件与报告）' in html


def test_round186_faq_jsonld_matches_visible_faq():
    html=F.product_html(F._load('FARAWAVE-01'))
    for q in ('这是什么产品？','31 mm、35 mm 和 FARAWAVE NAV 有什么区别？','ADVENT 和 ADVANTAGE AF 有什么不同？','召回 Z-2278-2025 是什么问题？','证据等级如何阅读？','页面上的中文是官方译本吗？'):
        assert html.count(q) >= 2, q


def test_round199_s003_s007_not_split_into_source_links():
    html=F.product_html(F._load('FARAWAVE-01'))
    assert 'href="#src-S00"' not in html
    assert 'S003/S007' in html


def test_flagship_publish_generic_basic_archives():
    for slug, name in F._SLUGS.items():
        data = F._load(name)
        pkg = F._pkg(name)
        ok, missing = F._basic_gate(name, data, pkg)
        if not ok:
            # 13-MINDRAY-EPM10 (Kimi Agent02, PR #2238/#2244) ships with fewer than 8 sources and is shown as
            # 「研究更新中」 without a public dossier link until the evidence gate passes.
            assert name == '13-MINDRAY-EPM10' and missing == ['sources<8'], (name, missing)
            continue
        if name in F._FLEET_IDS:
            continue  # the 200-row fleet batch has its own L1-draft template (test_flagship_fleet_publish)
        html = F.generic_product_html(name)
        assert len(html) > 30000, name
        assert '已核实基础档案' in html and '原始证据中心' in html
        assert 'id="fp-specs"' in html and 'id="fp-publication"' in html
        assert '数据核验' in html and ('None' not in html[-4000:])
    idx = F.index_html()
    for slug in list(F._SLUGS) + ['farawave-31mm']:
        if slug == 'mindray-epm10':
            assert '/flagship/' + slug not in idx  # unpublished: card has no link
            continue
        assert '/flagship/' + slug in idx, slug
    assert '已核实基础档案' in idx
    assert '研究维度' not in idx
    assert '/flagship/intellivue-mx850' in F.index_html('00884838070790')
    assert '/flagship/evita-v800' in F.index_html('', '呼吸麻醉')
    assert '/flagship/evita-v800' not in F.index_html('', '患者监护')


def test_flagship_publish_page_level_evidence():
    html = F.product_html(F._load('FARAWAVE-01'))
    assert html.count('#page=') >= 20
    assert 'id="fp-page-loc"' in html
    assert 'P230030B.pdf#page=5' in html
    assert 'P230030B.pdf#page=2' in html
    assert 'P230030C.pdf#page=2' in html
    assert 'P230030C.pdf#page=3' in html
    assert 'P230030C.pdf#page=7' in html
    assert 'P230030S007B.pdf#page=6' in html
    assert 'P230030S007B.pdf#page=15' in html
    assert 'P230030S007D.pdf#page=2' in html
    assert 'PDF 物理第 <b>5</b> 页' in html
    # Page-level jumps label the source title + physical page (the old S05 p2 ↗ shorthand was replaced);
    # the IFU page-2/5 targets must still be present and clickable.
    assert '第2页 ↗' in html and '第5页 ↗' in html
    assert 'P230030C.pdf#page=2' in html and 'P230030C.pdf#page=3' in html


def test_flagship_publish_generic_page_locators():
    for slug, name in F._SLUGS.items():
        if name == '13-MINDRAY-EPM10':
            continue  # 研究更新中（gate sources<8）无公开产品页
        if name in F._FLEET_IDS:
            continue  # fleet rows register page locators only where their research packages carry them
        html = F.generic_product_html(name)
        assert 'id="fp-page-loc"' in html, name
        assert 'PDF 物理第' in html, name
    for name, needle in [('06-INTELLIVUE-MX850','K210906.pdf#page=2'),('03-TRICLIP-G4','P230007B.pdf#page='),('04-EVOQUE','P230013B.pdf#page='),('05-VOLUSON-SIGNATURE-20','K233692.pdf#page='),('08-HUGO-RAS','K250725.pdf#page='),('09-HARMONIC-1100','K254196.pdf#page='),('10-MASIMO-ROOT','K151644.pdf#page=')]:
        html = F.generic_product_html(name)
        assert needle in html, (name, needle)
        assert html.count('#page=') >= 5, name


def test_integration_paper_product_association():
    html = F.product_html(F._load('FARAWAVE-01'))
    for pmid in ('40412875','41985549','39694575','39515496'):
        assert pmid in html
        assert '/paper?id=' + pmid in html
    assert '精确型号直接研究' in html and '产品系列直接研究' in html and '技术路线 / 方法相关' in html
    assert '关联等级' in html and 'id="fp-papers"' in html
    generic = F.generic_product_html('06-INTELLIVUE-MX850')
    assert 'id="fp-papers"' in generic and '39995316' in generic
    assert '同领域候选' in generic and 'PubMed 检索边界' in generic
    evita = F.generic_product_html('07-EVITA-V800')
    assert '当前无经核实的型号直接研究' in evita and '命中 0 条' in evita
    vol = F.generic_product_html('05-VOLUSON-SIGNATURE-20')
    assert 'Voluson Signature 20' in vol and '命中 0 条' in vol
    rev = F.paper_product_links_html('40412875')
    assert '/flagship/farawave-31mm' in rev and '产品系列直接研究' in rev
    rev_mx = F.paper_product_links_html('39995316')
    assert '/flagship/intellivue-mx850' in rev_mx and '同领域候选' in rev_mx
    assert F.paper_product_links_html('99999999') == ''


def test_integration_generic_report_pdfs():
    root = F._repo_root()
    for slug, name in F._SLUGS.items():
        if name == '13-MINDRAY-EPM10':
            continue  # not published yet (gate sources<8) — no public page and no download link
        assert '/flagship/' + slug + '/report.pdf' in F.generic_product_html(name)
        if name in F._FLEET_IDS:
            p = root / 'docs' / 'flagship-fleet' / name / (slug + '-report.pdf')
        else:
            p = root / 'docs' / 'flagship-001' / name / (slug + '-report.pdf')
        assert p.is_file(), p
        # Kimi Agent02 PDFs (11/12) are ~22 KB text reports; fleet reports ~15 KB; older ones embed images/fonts.
        assert p.stat().st_size > 10000, (slug, p.stat().st_size)


def test_integration_micra_evita_page_locators():
    micra = F.generic_product_html('02-MICRA-AV2')
    assert 'P150033B.pdf#page=23' in micra and 'P150033B.pdf#page=36' in micra
    assert 'LEGACY Micra TPS' in micra and 'not Micra AV2' in micra
    evita = F.generic_product_html('07-EVITA-V800')
    assert 'K253647.pdf#page=4' in evita and 'K253647.pdf#page=6' in evita
    assert 'automated driving-pressure' in evita and 'NTP' in evita
    assert micra.count('#page=') >= 4 and evita.count('#page=') >= 4


def test_integration_patent_paper_links():
    html = F.product_html(F._load("FARAWAVE-01"))
    assert 'id="fp-patent-links"' in html
    assert "WO2018201037A1" in html and "US10172673B2" in html
    assert "技术术语/技术结构相关" in html
    assert "不建立共同发明人关系" in html
    assert "共同发明人/作者候选" in html
    rev = F.paper_patent_links_html("40412875")
    assert "WO2018201037A1" in rev and "技术术语/技术结构相关" in rev
    assert F.paper_patent_links_html("99999999") == ""


def test_integration_search_flagship_suggestions():
    assert "/flagship/intellivue-mx850" in F.flagship_search_suggestions_html("飞利浦")
    assert "/flagship/farawave-31mm" in F.flagship_search_suggestions_html("脉冲电场消融")
    assert "/flagship/hugo-ras" in F.flagship_search_suggestions_html("美敦力吻合器")
    page = F.inject_flagship_search_suggestions("<main><p>x</p></main>", "FARAWAVE")
    assert "search-flagship-suggestions" in page and "/flagship/farawave-31mm" in page
    assert F.flagship_search_suggestions_html("无关查询xyz") == ""
