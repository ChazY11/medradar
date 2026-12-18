#!/usr/bin/env python3
from pathlib import Path
import csv, hashlib, json, re
from pypdf import PdfReader

BASE=Path(__file__).resolve().parents[1]
REPORT_DIR=BASE/'reports'
ORDER=['01_ma_capital_flows','02_abbott_dexcom_cgm','03_boston_scientific_portfolio','04_jnj_robotic_digital_surgery','05_gehc_post_spinoff_strategy','06_bd_platform_moat','07_ai_investment_to_fda','08_patents_talent_migration','09_next_generation_platforms','10_china_rd_priorities']
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def count_csv(p):
 with p.open(encoding='utf-8-sig',newline='') as f: return sum(1 for _ in csv.DictReader(f))
def han(p): return len(re.findall(r'[\u4e00-\u9fff]',p.read_text(encoding='utf-8')))
reports=[]
for slug in ORDER:
 d=REPORT_DIR/slug
 meta=json.loads((d/'metadata.json').read_text(encoding='utf-8'))
 reports.append({
  'report_id':slug,'title':meta['title'],'as_of':meta['as_of'],'companies':meta['companies'],'technology_domains':meta['technology_domains'],
  'paths':{'markdown':f'reports/{slug}/report.md','pdf':f'reports/{slug}/report.pdf','sources':f'reports/{slug}/sources.csv','key_data':f'reports/{slug}/key_data.csv','signals':f'reports/{slug}/signals.csv','metadata':f'reports/{slug}/metadata.json'},
  'sha256':{'markdown':sha(d/'report.md'),'pdf':sha(d/'report.pdf'),'sources':sha(d/'sources.csv'),'key_data':sha(d/'key_data.csv'),'signals':sha(d/'signals.csv'),'metadata':sha(d/'metadata.json')},
  'counts':{'han_characters':han(d/'report.md'),'pdf_pages':len(PdfReader(str(d/'report.pdf')).pages),'sources':count_csv(d/'sources.csv'),'key_data_rows':count_csv(d/'key_data.csv'),'monitoring_signals':count_csv(d/'signals.csv')},
  'confidence':meta['confidence'],'production_write':False
 })
manifest={'schema':'medradar.research-index.v1','project':'US-MEDTECH-001-E','generated_at':'2026-12-18T00:00:00Z','evidence_cutoff':'2026-12-18','branch':'research/us-medtech-001-e','production_write':False,'report_count':len(reports),'reports':reports}
(BASE/'index').mkdir(exist_ok=True)
(BASE/'index/manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
with (BASE/'index/research_records.jsonl').open('w',encoding='utf-8') as f:
 for r in reports:
  f.write(json.dumps({'subject':r['report_id'],'title':r['title'],'kind':'external_deep_research','generated_at':r['as_of'],'sections':['执行摘要','证据分析','反面证据','置信度','监测信号','中国企业'],'facts_count':r['counts']['key_data_rows'],'gaps_count':0,'evidence_count':r['counts']['sources'],'provenance':r['paths'],'production_write':False},ensure_ascii=False)+'\n')
(BASE/'index/MEDRADAR_INGESTION.md').write_text('''# MedRadar 研究索引适配说明\n\n本目录为 US-MEDTECH-001-E 的候选只读接入资产，不直接写生产数据库，也不表示报告已经出现在 medradar.icu。\n\n- `manifest.json`：十份报告的路径、标题、主题、哈希、字数、PDF 页数、来源、关键数据与信号统计。\n- `research_records.jsonl`：每行一个外部研究候选，保留原始 Markdown/PDF/CSV 路径，不覆盖自动研究档案。\n- 接入前应在测试环境校验 10 个 `report_id`、全部文件存在性和 SHA-256；来源仍回到 FDA、SEC、公司公告、临床与专利原文。\n- 分析师评分、条件成功区间与公司估计必须保留 `analyst_rubric`、`company_estimate` 或对应置信度，不得转换成自动事实。\n- `production_write=false`，分支为 `research/us-medtech-001-e`。接入需另行审核数据契约，不修改生产表、不触发 research-refresh。\n''',encoding='utf-8')
print(json.dumps({'report_count':len(reports),'manifest':str(BASE/'index/manifest.json'),'total_sources':sum(r['counts']['sources'] for r in reports),'total_signals':sum(r['counts']['monitoring_signals'] for r in reports),'total_pdf_pages':sum(r['counts']['pdf_pages'] for r in reports)},ensure_ascii=False))
