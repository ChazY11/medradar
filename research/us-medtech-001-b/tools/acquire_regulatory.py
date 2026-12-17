#!/usr/bin/env python3
"""Build a product-scoped FDA evidence store by reusing MedRadar document primitives."""
from __future__ import annotations
import hashlib, json, os, re, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
import requests

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO))
from medradar.radar import fda_documents, pdf as mr_pdf
from tools.ops.fda_docs_gap import candidates

RAW = ROOT / 'evidence' / 'raw'
MED = ROOT / 'evidence' / 'medradar'
DB = ROOT / 'evidence' / 'medradar_research.sqlite'
NOW = datetime.now(timezone.utc).isoformat()
S = requests.Session()
S.headers.update({'User-Agent':'MedRadar-US-MedTech-001B/1.0 (public evidence research)'})

PMA_IDS = ['P230030','P230017','P140031','P100009','P130013','P200006','P110019','P170013','P160043','P170030','P230035','P200035','P190028','P220026','P220023','P230036','P200039','P240006']
PMA_QUERIES = ['AFFERA','SPHERE-9','EVOQUE','TRICLIP','PASCAL','WATCHMAN','SAPIEN','MITRACLIP']
K_QUERIES = ['ENSITE','CARTO','OCTARAY','QDOT','VARIPULSE','THERMOCOOL','RHYTHMIA','OPTICROSS','ILAB','DRAGONFLY','OPTIS','ULTREON','EAGLE EYE','INTRASIGHT','ACIST','FARAWAVE','SPHERE-9']

def get_json(endpoint, params, name):
    url='https://api.fda.gov/device/'+endpoint+'.json?'+urlencode(params)
    try:
        r=S.get(url,timeout=60)
        payload=r.json() if r.content else {}
    except Exception as e:
        payload={'transport_error':f'{type(e).__name__}: {e}'}; r=None
    record={'request_url':url,'status':r.status_code if r is not None else 0,'fetched_at':NOW,'payload':payload}
    (RAW/f'{name}.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),'utf-8')
    time.sleep(.3)
    return record

def identities():
    summary={'pma':{},'510k':{}}
    for pid in PMA_IDS:
        rec=get_json('pma',{'search':f'pma_number:{pid}','limit':1000},f'pma_{pid}')
        rows=rec['payload'].get('results',[])
        summary['pma'][pid]={'status':rec['status'],'rows':len(rows),'base':[{'trade_name':x.get('trade_name'),'applicant':x.get('applicant'),'decision_date':x.get('decision_date'),'supplement_number':x.get('supplement_number'),'product_code':x.get('product_code')} for x in rows if not x.get('supplement_number') or x.get('supplement_number')=='S000']}
    for q in PMA_QUERIES:
        rec=get_json('pma',{'search':f'trade_name:"{q}"','limit':100,'sort':'decision_date:desc'},'pma_query_'+re.sub(r'[^A-Z0-9]+','_',q))
        rows=rec['payload'].get('results',[])
        summary['pma'][q]={'status':rec['status'],'rows':len(rows),'recent':[{'pma_number':x.get('pma_number'),'supplement_number':x.get('supplement_number'),'trade_name':x.get('trade_name'),'applicant':x.get('applicant'),'decision_date':x.get('decision_date')} for x in rows[:8]]}
    for q in K_QUERIES:
        rec=get_json('510k',{'search':f'device_name:"{q}"','limit':100,'sort':'decision_date:desc'},'k_query_'+re.sub(r'[^A-Z0-9]+','_',q))
        rows=rec['payload'].get('results',[])
        summary['510k'][q]={'status':rec['status'],'rows':len(rows),'recent':[{'k_number':x.get('k_number'),'device_name':x.get('device_name'),'applicant':x.get('applicant'),'decision_date':x.get('decision_date'),'product_code':x.get('product_code')} for x in rows[:8]]}
    (RAW/'identity_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),'utf-8')
    return summary

def extract_text(data):
    try:
        import pypdf, io
        reader=pypdf.PdfReader(io.BytesIO(data))
        text='\n\n'.join((p.extract_text() or '') for p in reader.pages)
        if len(text.strip())>100: return text,len(reader.pages),'pypdf'
    except Exception:
        pass
    extracted=mr_pdf.extract_text(data)
    return getattr(extracted,'text','') or '',None,'medradar_stdlib'

def download_documents(ids):
    conn=fda_documents.connect(DB)
    log=[]
    for pid in ids:
        # B is the usual PMA SSED; for 510(k), the base K PDF is the summary/letter packet.
        urls=[u for u in candidates(pid) if (pid.startswith('K') and u.endswith(pid+'.pdf')) or (pid.startswith('P') and u.endswith(pid+'B.pdf'))]
        outcome={'product_id':pid,'tried':[]}
        for url in urls:
            try:
                r=S.get(url,timeout=90)
                outcome['tried'].append({'url':url,'status':r.status_code,'bytes':len(r.content)})
                if r.status_code!=200 or not r.content.startswith(b'%PDF'): continue
                data=r.content
                text,pages,extractor=extract_text(data)
                if len(text.strip())<500:
                    outcome['tried'][-1].update(rejected='insufficient_text',chars=len(text)); continue
                digest=hashlib.sha256(data).hexdigest()
                stem=url.rsplit('/',1)[-1]
                (RAW/stem).write_bytes(data)
                (RAW/(stem+'.txt')).write_text(text,'utf-8')
                doc=fda_documents.Document(product_id=pid,submission_kind='510k_summary' if pid.startswith('K') else 'pma_ssed',source_url=url,sha256=digest,bytes=len(data),pages=pages,text_chars=len(text),text_state='extracted',title=pid,fetched_at=NOW,licence_note='FDA public record; factual quotation with provenance')
                docid=fda_documents.store_document(conn,doc)
                sections=fda_documents.find_sections(text)
                if sections: fda_documents.store_sections(conn,docid,sections)
                conn.commit()
                outcome.update(stored=True,document_id=docid,url=url,sha256=digest,bytes=len(data),pages=pages,text_chars=len(text),sections=len(sections),extractor=extractor)
                break
            except Exception as e:
                outcome['tried'].append({'url':url,'error':f'{type(e).__name__}: {e}'})
        outcome.setdefault('stored',False)
        log.append(outcome)
        time.sleep(.4)
    conn.close()
    (RAW/'document_ingest_log.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),'utf-8')
    return log

def medradar_pages():
    subjects=['P230030','P230017','P140031','K262974','ev_1c2569d8b6c9d1741cbac01d']
    out=[]
    for subject in subjects:
        url='https://medradar.icu/research/'+subject
        try:
            r=S.get(url,timeout=45)
            (MED/f'{subject}.html').write_text(r.text,'utf-8')
            out.append({'subject':subject,'url':url,'status':r.status_code,'bytes':len(r.content),'fetched_at':NOW})
        except Exception as e: out.append({'subject':subject,'url':url,'error':str(e),'fetched_at':NOW})
    (MED/'snapshot_manifest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf-8')
    return out

if __name__=='__main__':
    RAW.mkdir(parents=True,exist_ok=True); MED.mkdir(parents=True,exist_ok=True)
    mode=sys.argv[1] if len(sys.argv)>1 else 'identities'
    if mode=='identities':
        summary=identities()
        print(json.dumps({'pma_queries':{k:v for k,v in summary['pma'].items() if k in PMA_QUERIES},'k_queries':summary['510k']},ensure_ascii=False,indent=2))
    elif mode=='documents':
        ids=sys.argv[2:] or PMA_IDS
        print(json.dumps(download_documents(ids),ensure_ascii=False,indent=2))
    elif mode=='medradar': print(json.dumps(medradar_pages(),ensure_ascii=False,indent=2))
