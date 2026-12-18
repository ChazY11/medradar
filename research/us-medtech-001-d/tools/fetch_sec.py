#!/usr/bin/env python3
"""Archive SEC company identity, annual filings and R&D XBRL facts without scraping aggregators."""
from __future__ import annotations
import argparse,json,time
from datetime import datetime,timezone
from pathlib import Path
import requests
UA="MedRadar research contact research@medradar.icu"

def main():
 p=argparse.ArgumentParser();p.add_argument('tickers',nargs='+');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 h={'User-Agent':UA};s=requests.Session();s.headers.update(h)
 tickers=s.get('https://www.sec.gov/files/company_tickers.json',timeout=45).json()
 lookup={r['ticker']:r for r in tickers.values()}
 # Hologic's CIK remains valid in submissions/XBRL even if its ticker is absent
 # from the current listed-company map after a corporate transaction.
 lookup.setdefault('HOLX',{'ticker':'HOLX','cik_str':859737,'title':'HOLOGIC INC (former NASDAQ ticker)'})
 out={'accessed_at':datetime.now(timezone.utc).isoformat(),'companies':[]}
 for ticker in a.tickers:
  row=lookup[ticker];cik=str(row['cik_str']).zfill(10)
  item={'ticker':ticker,'cik':cik,'name':row['title']}
  u=f'https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/ResearchAndDevelopmentExpense.json'
  r=s.get(u,timeout=45);item['concept_url']=u;item['concept_status']=r.status_code
  if r.ok:
   facts=r.json();item['label']=facts.get('label');item['description']=facts.get('description')
   vals=[x for x in facts.get('units',{}).get('USD',[]) if x.get('form')=='10-K']
   item['annual_rd']=vals[-12:]
  suburl=f'https://data.sec.gov/submissions/CIK{cik}.json';r=s.get(suburl,timeout=45);item['submissions_status']=r.status_code
  if r.ok:
   sub=r.json();recent=sub['filings']['recent'];item['annual_filings']=[]
   for i,form in enumerate(recent['form']):
    if form!='10-K':continue
    acc=recent['accessionNumber'][i];doc=recent['primaryDocument'][i]
    item['annual_filings'].append({'accession':acc,'filing_date':recent['filingDate'][i],
     'report_date':recent['reportDate'][i],'primary_document':doc,
     'url':f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-','')}/{doc}"})
    if len(item['annual_filings'])>=3:break
  out['companies'].append(item);print(ticker,len(item.get('annual_rd',[])),len(item.get('annual_filings',[])));time.sleep(.2)
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
