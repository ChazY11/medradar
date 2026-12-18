#!/usr/bin/env python3
"""Markdown-first HTML projection for the kimi-pdf HTML route."""
from __future__ import annotations
import argparse,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'vendor'))
import markdown
from bs4 import BeautifulSoup

ROOT=Path(__file__).resolve().parents[1]
PDF_SCRIPT='/app/.agents/plugins/kimi-pdf/skills/kimi-pdf/scripts/html_to_pdf.js'
CSS=r'''
body{margin:0;padding:0;color:#333;font-family:"Noto Serif CJK SC","Noto Serif SC",serif;font-size:10.5pt;line-height:1.58;text-align:justify;text-align-last:left;string-set:doctitle ""}
@page{size:A4;margin:20mm 18mm 20mm 18mm;@top-center{content:string(doctitle);font-size:8pt;color:#666}@bottom-center{content:counter(page);font-size:8pt}}
@page:first{margin:0;@top-center{content:none}@bottom-center{content:none}}
.cover{width:210mm;height:297mm;margin:0;position:relative;overflow:hidden;page-break-after:always;background:#f4f1ea}
.cover:before{content:"";position:absolute;left:18mm;top:18mm;width:38mm;height:5mm;background:#184d47}
.cover:after{content:"";position:absolute;right:18mm;bottom:18mm;width:55mm;height:55mm;border:1px solid #184d47}
.cover-content{position:absolute;left:20mm;right:20mm;top:66mm}
.cover-kicker{font-family:"Noto Sans CJK SC",sans-serif;font-size:10pt;letter-spacing:1px;color:#184d47}
.cover-title{font-family:"Noto Sans CJK SC",sans-serif;font-size:26pt;line-height:1.28;color:#184d47;margin:12mm 0 8mm}
.cover-subtitle{font-size:13pt;color:#555;border-left:3px solid #c47f2a;padding-left:5mm}
.cover-meta{position:absolute;left:20mm;bottom:28mm;font-size:10pt;line-height:1.8;color:#555}
h1{string-set:doctitle content();font-family:"Noto Sans CJK SC",sans-serif;font-size:19pt;color:#184d47;line-height:1.3;margin:0 0 8mm;border-bottom:2px solid #184d47;padding-bottom:4mm}
h2{font-family:"Noto Sans CJK SC",sans-serif;font-size:14pt;color:#184d47;margin:8mm 0 3mm;page-break-after:avoid}
h3{font-family:"Noto Sans CJK SC",sans-serif;font-size:11.5pt;color:#263238;margin:5mm 0 2mm;page-break-after:avoid}
p{margin:0 0 3.2mm;orphans:2;widows:2}strong{color:#173f3a}ul,ol{margin:0 0 3mm 6mm;padding-left:4mm}li{margin-bottom:1.4mm}
a{color:#245c74;text-decoration:none;word-break:break-all}img{max-width:100%;height:auto}p>img{display:block;margin:4mm auto 2mm;max-height:155mm;object-fit:contain}
table{width:100%;max-width:100%;border-collapse:collapse;margin:4mm 0 5mm;font-family:"Noto Sans CJK SC",sans-serif;font-size:8pt;line-height:1.4;table-layout:fixed}
thead{display:table-header-group}th,td{padding:2mm 1.5mm;vertical-align:top;overflow-wrap:anywhere}th{border-top:1.5px solid #333;border-bottom:1px solid #333;background:#f5f5f5;font-weight:bold}td{border-bottom:.5px solid #bbb}tbody tr:last-child td{border-bottom:1.5px solid #333}tr{page-break-inside:avoid}
blockquote{border-left:3px solid #c47f2a;padding-left:4mm;margin:4mm 0;color:#555}code{font-family:monospace;font-size:9pt;word-break:break-word}pre{white-space:pre-wrap;max-width:100%;background:#f5f5f5;padding:3mm}
.meta{font-family:"Noto Sans CJK SC",sans-serif;color:#666;font-size:9pt}.notice{border-left:3px solid #184d47;padding-left:4mm}
'''
def render(rid):
 md_path=ROOT/'reports'/f'{rid}.md';text=md_path.read_text(encoding='utf-8')
 title=text.splitlines()[0].lstrip('# ').strip()
 body=markdown.markdown(text,extensions=['tables','fenced_code','sane_lists'])
 page_css = CSS + ('body{font-size:10.1pt}' if rid == 'R07' else '')
 html=f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>{title}</title><style>{page_css}</style></head><body>
 <section class="cover"><div class="cover-content"><div class="cover-kicker">MEDRADAR · US MEDTECH DEEP RESEARCH 001-D</div><h1 class="cover-title">{title}</h1><p class="cover-subtitle">医学影像与精准诊断 · 独立企业技术研究报告</p></div><div class="cover-meta">Founder：易靖翔（Chaz）<br>研究日期：2026-12-17<br>证据：MedRadar 生产系统＋FDA＋SEC＋PubMed<br>公开事实、分析判断与证据缺口分列</div></section>
 <main>{body}</main></body></html>'''
 out=ROOT/'reports'/f'{rid}.html';out.write_text(html,encoding='utf-8')
 pdf=ROOT/'reports'/f'{rid}.pdf'
 cmd=['node',PDF_SCRIPT,str(out),'--output',str(pdf)]
 result=subprocess.run(cmd,capture_output=True,text=True,timeout=240)
 (ROOT/'reports'/f'{rid}.render.log').write_text(result.stdout+'\n'+result.stderr,encoding='utf-8')
 print(rid,result.returncode,result.stdout[-1200:],result.stderr[-500:])
 return result.returncode

def main():
 p=argparse.ArgumentParser();p.add_argument('ids',nargs='+');a=p.parse_args();rc=0
 for rid in a.ids:rc=max(rc,render(rid))
 raise SystemExit(rc)
if __name__=='__main__':main()
