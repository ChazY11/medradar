#!/usr/bin/env python3
import json, re, sys, hashlib, subprocess
from pathlib import Path
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / 'reports'
RUNS = ROOT / 'verifier' / 'runs'
EXPECTED = [f'R{i:02d}' for i in range(1, 11)]
REQUIRED_SECTIONS = ['决策摘要', '范围与方法', '结构与工作原理', '材料', '代际', 'FDA', '临床', '安全', '专利', '商业', '技术壁垒', '中国企业', '不确定性']
EVIDENCE_FIELDS = {'evidence_id','report_id','source_class','issuer','title','url','accessed_at','product_scope','supports','limitations'}
PLACEHOLDERS = ['[TARGET]','[DATE]','[COUNT]','TODO','TBD','待补充占位']
PRIMARY = {'regulator','trial_registry','peer_reviewed','patent','sec_filing','official_label','official_manual'}

def cjk_count(text):
    return len(re.findall(r'[\u3400-\u4dbf\u4e00-\u9fff]', text))

def main():
    errors, metrics = [], {}
    dirs = sorted(p for p in REPORTS.glob('R*') if p.is_dir())
    found = [p.name.split('_')[0] for p in dirs]
    if found != EXPECTED:
        errors.append(f'report ids: expected {EXPECTED}, got {found}')
    for folder in dirs:
        rid = folder.name.split('_')[0]
        paths = {k: folder / v for k,v in {'md':'报告.md','pdf':'报告.pdf','evidence':'证据清单.jsonl','metadata':'研究元数据.json'}.items()}
        for kind,p in paths.items():
            if not p.exists() or p.stat().st_size == 0: errors.append(f'{rid}: missing/empty {p.name}')
        if not paths['md'].exists(): continue
        text = paths['md'].read_text('utf-8')
        cjk = cjk_count(text)
        links = re.findall(r'\[[^\]]+\]\((https?://[^)]+)\)', text)
        figures = re.findall(r'!\[[^\]]*\]\([^)]+\)', text)
        tables = len(re.findall(r'^\|(?:\s*:?-+:?\s*\|)+$', text, re.M))
        metrics[rid] = {'cjk':cjk,'inline_links':len(links),'unique_links':len(set(links)),'figures':len(figures),'tables':tables}
        if cjk < 7000: errors.append(f'{rid}: CJK {cjk}<7000')
        if len(links) < 30: errors.append(f'{rid}: inline links {len(links)}<30')
        if len(figures) < 3: errors.append(f'{rid}: figures {len(figures)}<3')
        if tables < 5: errors.append(f'{rid}: tables {tables}<5')
        for sec in REQUIRED_SECTIONS:
            if sec not in text: errors.append(f'{rid}: missing section concept {sec}')
        for token in PLACEHOLDERS:
            if token in text: errors.append(f'{rid}: unresolved placeholder {token}')
        for marker in ['监管批准','临床有效性','工程指标','商业成功']:
            if marker not in text: errors.append(f'{rid}: missing evidence separation {marker}')
        if paths['evidence'].exists():
            records=[]
            for n,line in enumerate(paths['evidence'].read_text('utf-8').splitlines(),1):
                if not line.strip(): continue
                try: rec=json.loads(line)
                except Exception as e: errors.append(f'{rid}: evidence line {n} invalid JSON {e}'); continue
                records.append(rec)
                missing=EVIDENCE_FIELDS-set(rec)
                if missing: errors.append(f'{rid}: evidence line {n} missing {sorted(missing)}')
                if rec.get('report_id') != rid: errors.append(f'{rid}: evidence line {n} wrong report_id')
                if not str(rec.get('url','')).startswith('http'): errors.append(f'{rid}: evidence line {n} invalid URL')
            primary=sum(r.get('source_class') in PRIMARY for r in records)
            metrics[rid].update(evidence=len(records),primary=primary,primary_ratio=round(primary/max(1,len(records)),3))
            if len(records)<20: errors.append(f'{rid}: evidence {len(records)}<20')
            if primary/max(1,len(records))<0.70: errors.append(f'{rid}: primary ratio <0.70')
        if paths['metadata'].exists():
            try:
                meta=json.loads(paths['metadata'].read_text('utf-8'))
                for k in ['schema','report_id','title','subjects','regulatory_ids','evidence_ids','medradar_sources','research_gaps','generated_files']:
                    if k not in meta: errors.append(f'{rid}: metadata missing {k}')
            except Exception as e: errors.append(f'{rid}: metadata invalid {e}')
        if paths['pdf'].exists():
            try:
                import pypdf
                reader=pypdf.PdfReader(str(paths['pdf']))
                pages=len(reader.pages)
                extracted=''.join((p.extract_text() or '') for p in reader.pages)
                metrics[rid]['pdf_pages']=pages
                metrics[rid]['pdf_cjk']=cjk_count(extracted)
                if pages<12: errors.append(f'{rid}: PDF pages {pages}<12')
                if cjk_count(extracted)<3000: errors.append(f'{rid}: PDF text extraction too low')
            except Exception as e: errors.append(f'{rid}: PDF unreadable {e}')
    for name in ['研究总览.md','MedRadar缺陷与改进.md','MANIFEST.sha256']:
        if not (ROOT/name).exists(): errors.append(f'missing shared deliverable {name}')
    result={'timestamp':datetime.now(timezone(timedelta(hours=8))).isoformat(),'command':'python3 verifier/v1/verify.py','metrics':metrics,'errors':errors,'exit_code':1 if errors else 0}
    RUNS.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone(timedelta(hours=8))).strftime('%Y%m%dT%H%M%S%z')
    (RUNS/f'{stamp}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return result['exit_code']
if __name__=='__main__': sys.exit(main())
