#!/usr/bin/env python3
import json, re, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SKILL=Path('/app/.agents/plugins/kimi-pdf/skills/kimi-pdf')

def main(folder):
    folder=Path(folder).resolve()
    md=folder/'报告.md'; meta=json.loads((folder/'研究元数据.json').read_text('utf8'))
    html=folder/'报告.html'
    subprocess.run(['pandoc',str(md),'--standalone','--toc','--toc-depth=2','--metadata','lang=zh-CN','--metadata','title='+meta['title'],'--css',str(ROOT/'assets'/'report_style.css'),'-o',str(html)],check=True)
    text=html.read_text('utf8')
    css=(ROOT/'assets'/'report_style.css').read_text('utf8')
    text=re.sub(r'<link rel="stylesheet" href="[^"]+" />','<style>'+css+'</style>',text)
    cover=f'''<div class="cover"><div class="cover-content"><div class="cover-kicker">MEDRADAR · TECHNOLOGY INTELLIGENCE · {meta['report_id']}</div><h1>{meta['title']}</h1><div class="cover-subtitle">器械结构 · 工程指标 · 监管代际 · 临床与安全 · 专利与商业化 · 中国进入机会</div></div><div class="cover-meta">US MEDTECH DEEP RESEARCH 001-B<br>证据截止：2026-12-17<br>隔离分支：research/us-medtech-001-b<br>版本：1.0</div></div>'''
    text=re.sub(r'(<body[^>]*>)',r'\1'+cover,text,count=1)
    html.write_text(text,'utf8')
    pdf=folder/'报告.pdf'
    subprocess.run(['node',str(SKILL/'scripts/html_to_pdf.js'),str(html),'--output',str(pdf)],check=True)
    qa=folder/'pdf-qa'
    subprocess.run(['python3',str(SKILL/'scripts/pdf.py'),'inspect',str(pdf),'-o',str(qa)],check=True)
    print(pdf)
if __name__=='__main__': main(sys.argv[1])
