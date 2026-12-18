#!/usr/bin/env python3
import hashlib,json,re
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
META={
'R01':('GE HealthCare 高端超声平台及 Voluson 技术演进',['GE HealthCare'],['超声','Voluson','SonoLyst'],'https://medradar.icu/research/K262393'),
'R02':('GE HealthCare LOGIQ 超声系统及人工智能应用',['GE HealthCare'],['超声','LOGIQ','UGFF'],'https://medradar.icu/research?q=LOGIQ&kind=device'),
'R03':('GE HealthCare SIGNA 磁共振技术与平台演进',['GE HealthCare'],['磁共振','SIGNA','Sonic DL','PET/MR'],'https://medradar.icu/research/K261303'),
'R04':('GE HealthCare 高端 CT 与光子计数技术布局',['GE HealthCare','Siemens Healthineers'],['CT','光子计数','Deep Silicon'],'https://medradar.icu/research?q=Revolution+CT&kind=device'),
'R05':('Butterfly Network 半导体超声技术路线',['Butterfly Network'],['CMUT','CMOS','手持超声'],'https://medradar.icu/research?q=Butterfly&kind=device'),
'R06':('Hologic 乳腺影像与数字断层成像技术',['Hologic'],['乳腺影像','DBT','C-View','3DQuorum'],'https://medradar.icu/research?q=Hologic&kind=device'),
'R07':('Abbott Alinity 体外诊断平台',['Abbott'],['IVD','Alinity','CMIA','PCR'],'https://medradar.icu/research?q=Alinity&kind=device'),
'R08':('Beckman Coulter 全实验室自动化及诊断设备体系',['Danaher','Beckman Coulter'],['TLA','DxA 5000','DxI 9000'],'https://medradar.icu/research/P850048'),
'R09':('美国医疗影像人工智能技术、监管及商业化格局',['Aidoc','GE HealthCare','a2z Radiology AI'],['影像 AI','PCCP','NTAP'],'https://medradar.icu/research'),
'R10':('美国下一代精准诊断设备与技术融合趋势',['Thermo Fisher Scientific'],['NGS','质谱','EXENT','Oncomine Dx'],'https://medradar.icu/research?q=Thermo+Fisher&kind=device'),
}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
now=datetime.now(timezone.utc).isoformat()
reports=[];records=[]
for rid,(title,companies,tags,medurl) in META.items():
 md=ROOT/'reports'/f'{rid}.md';pdf=ROOT/'reports'/f'{rid}.pdf';src=ROOT/'sources'/f'{rid}.sources.jsonl'
 sources=[json.loads(x) for x in src.read_text(encoding='utf-8').splitlines() if x.strip()]
 text=md.read_text(encoding='utf-8');links=re.findall(r'\]\((https?://[^)]+)\)',text)
 entry={'report_id':rid,'title':title,'companies':companies,'topics':tags,'language':'zh-CN','generated_at':now,
  'markdown':f'reports/{rid}.md','pdf':f'reports/{rid}.pdf','sources':f'sources/{rid}.sources.jsonl',
  'assets':[f'assets/{rid}-architecture.svg',f'assets/{rid}-timeline.svg'],
  'sha256':{'markdown':sha(md),'pdf':sha(pdf),'sources':sha(src)},
  'evidence':{'total_sources':len(sources),'medradar_sources':sum(x['origin']=='medradar' for x in sources),
   'external_sources':sum(x['origin']=='external' for x in sources),'inline_links':len(links),
   'medradar_record':medurl},
  'gaps':['未公开硬件实现与供应链细节不作推断','厂商验证不等于独立临床优效','产品代际与版本需逐条核对']}
 reports.append(entry)
 sections=[]
 for sid,name,status,facts in [
  ('executive_summary','执行摘要','present',['形成独立技术判断与科曼启示']),
  ('technical_architecture','核心架构与信号链','present',['按公开证据拆分硬件、采集、算法和系统层']),
  ('regulatory','FDA 与临床证据','present',[f'{len(sources)} 条结构化来源，{len(links)} 个行内链接']),
  ('competition','竞争与研发壁垒','present',['区分厂商、独立研究、专利与研发口径']),
  ('comen','科曼医疗参考方向','present',['形成场景化可执行验证清单']),
  ('evidence_gaps','证据缺口','present',entry['gaps'])]:
  sections.append({'id':sid,'title':name,'status':status,'facts':facts,
   'evidence':[{'table':'external_source_index','key':rid,'rows':len(sources)}] if sid!='evidence_gaps' else [],
   'gap':'；'.join(entry['gaps']) if sid=='evidence_gaps' else ''})
 records.append({'subject':f'USMED-001D-{rid}','title':title,'kind':'deep_research','generated_at':now,
  'sections':sections,'facts_count':len(links),'gaps_count':len(entry['gaps']),'evidence_count':len(sources),
  'provenance':{'report':f'reports/{rid}.md','pdf':f'reports/{rid}.pdf','source_file':f'sources/{rid}.sources.jsonl',
   'medradar_record':medurl,'branch':'research/us-medtech-001-d'}})
index={'schema':'medradar.research-index.v1','project':'US MEDTECH DEEP RESEARCH 001-D',
 'generated_at':now,'branch':'research/us-medtech-001-d','production_write':False,'report_count':len(reports),'reports':reports}
(ROOT/'index').mkdir(exist_ok=True)
(ROOT/'index/research_index.json').write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'index/research_records.jsonl').write_text('\n'.join(json.dumps(x,ensure_ascii=False) for x in records)+'\n',encoding='utf-8')
print('indexed',len(reports))
