#!/usr/bin/env python3
"""Acquire product-scoped trial, literature and safety records with immutable request metadata."""
from __future__ import annotations
import json, re, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
import requests

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence'/'raw'
OUT.mkdir(parents=True,exist_ok=True)
NOW=datetime.now(timezone.utc).isoformat()
S=requests.Session(); S.headers['User-Agent']='MedRadar-US-MedTech-001B/1.0'
PRODUCTS={
'R01':['FARAPULSE','FARAWAVE'],'R02':['EnSite X','Advisor HD Grid'],'R03':['CARTO OCTARAY','VARIPULSE'],
'R04':['PulseSelect','Affera Sphere-9'],'R05':['SAPIEN 3'],'R06':['MitraClip','PASCAL'],
'R07':['WATCHMAN FLX','Amplatzer Amulet'],'R08':['XIENCE','SYNERGY stent','Resolute Onyx','Orsiro'],
'R09':['Dragonfly OpStar','OptiCross HD','Kodama IVUS'],'R10':['Symplicity Spyral','Paradise renal denervation','Esprit BTK','Shockwave intravascular lithotripsy']}
PMANS={'R01':['P230030'],'R03':['P240006'],'R04':['P230017','P240013'],'R05':['P140031'],'R06':['P100009','P190028'],'R07':['P130013','P200006','P200035'],'R08':['P110019','P170013','P160043','P170030','P230035'],'R10':['P220026','P220023','P230036','P200039']}

def save(name,url,func):
    try:
        r=func(); status=r.status_code
        try: payload=r.json()
        except Exception: payload={'text':r.text[:2000]}
        rec={'request_url':url,'status':status,'fetched_at':NOW,'payload':payload}
    except Exception as e: rec={'request_url':url,'status':0,'fetched_at':NOW,'error':f'{type(e).__name__}: {e}'}
    (OUT/name).write_text(json.dumps(rec,ensure_ascii=False,indent=2),'utf-8')
    time.sleep(.35)
    return rec

def main():
    summary={}
    for rid,terms in PRODUCTS.items():
        summary[rid]={}
        for term in terms:
            slug=re.sub(r'[^A-Za-z0-9]+','_',term).strip('_')
            url='https://clinicaltrials.gov/api/v2/studies?'+urlencode({'query.term':f'"{term}"','pageSize':100,'format':'json'})
            rec=save(f'{rid}_{slug}_trials.json',url,lambda u=url:S.get(u,timeout=60))
            studies=rec.get('payload',{}).get('studies',[])
            # EuropePMC searches exact phrases, returning verifiable bibliographic metadata and abstracts.
            params={'query':f'TITLE_ABS:"{term}"','format':'json','pageSize':100,'resultType':'core'}
            url='https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urlencode(params)
            rec2=save(f'{rid}_{slug}_papers.json',url,lambda u=url:S.get(u,timeout=60))
            papers=rec2.get('payload',{}).get('resultList',{}).get('result',[])
            summary[rid][term]={'trials':len(studies),'trial_ids':[s.get('protocolSection',{}).get('identificationModule',{}).get('nctId') for s in studies[:20]],'papers':len(papers),'paper_ids':[{'pmid':p.get('pmid'),'doi':p.get('doi'),'title':p.get('title'),'year':p.get('pubYear')} for p in papers[:12]]}
        for pid in PMANS.get(rid,[]):
            for endpoint,field in [('recall','pma_number'),('event','device.pma_pmn_number')]:
                params={'search':f'{field}:{pid}','limit':100}
                url=f'https://api.fda.gov/device/{endpoint}.json?'+urlencode(params)
                rec=save(f'{rid}_{pid}_{endpoint}.json',url,lambda u=url:S.get(u,timeout=60))
                total=rec.get('payload',{}).get('meta',{}).get('results',{}).get('total')
                summary[rid][pid+'_'+endpoint]={'status':rec['status'],'total':total,'rows':len(rec.get('payload',{}).get('results',[]))}
    (OUT/'clinical_safety_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
