#!/usr/bin/env python3
"""Retrieve PubMed metadata/abstracts through NCBI E-utilities with bounded queries."""
from __future__ import annotations
import argparse,json,time,xml.etree.ElementTree as ET
from datetime import datetime,timezone
from pathlib import Path
import requests
BASE='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
UA='MedRadar research contact research@medradar.icu'

def text(node): return ''.join(node.itertext()) if node is not None else ''
def main():
 p=argparse.ArgumentParser();p.add_argument('--query',action='append',required=True);p.add_argument('--limit',type=int,default=5);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 s=requests.Session();s.headers['User-Agent']=UA
 out={'accessed_at':datetime.now(timezone.utc).isoformat(),'queries':[]}
 for q in a.query:
  item={'query':q,'url':BASE+'esearch.fcgi'}
  try:
   r=s.get(BASE+'esearch.fcgi',params={'db':'pubmed','term':q,'retmode':'json','retmax':a.limit,'sort':'relevance'},timeout=45);r.raise_for_status()
   data=r.json()['esearchresult'];ids=data['idlist'];item.update(count=int(data['count']),pmids=ids)
   time.sleep(.4)
   if ids:
    r=s.get(BASE+'efetch.fcgi',params={'db':'pubmed','id':','.join(ids),'retmode':'xml'},timeout=45);r.raise_for_status()
    root=ET.fromstring(r.content);papers=[]
    for art in root.findall('.//PubmedArticle'):
     med=art.find('MedlineCitation');article=med.find('Article');journal=article.find('Journal')
     doi=''
     for eid in art.findall('PubmedData/ArticleIdList/ArticleId'):
      if eid.attrib.get('IdType')=='doi':doi=text(eid)
     abstracts=[]
     for ab in article.findall('.//AbstractText'):
      label=ab.attrib.get('Label');value=text(ab);abstracts.append((label+': ' if label else '')+value)
     papers.append({'pmid':text(med.find('PMID')),'title':text(article.find('ArticleTitle')),
      'journal':text(journal.find('Title')) if journal is not None else '',
      'year':text(journal.find('.//PubDate/Year')) if journal is not None else '',
      'doi':doi,'abstract':'\n'.join(abstracts),
      'url':'https://pubmed.ncbi.nlm.nih.gov/'+text(med.find('PMID'))+'/'})
    item['papers']=papers
   time.sleep(.4)
  except Exception as exc:item['error']=f'{type(exc).__name__}: {exc}'
  out['queries'].append(item);print(q,item.get('count'),len(item.get('papers',[])),item.get('error',''))
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
