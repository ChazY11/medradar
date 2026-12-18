#!/usr/bin/env python3
from pathlib import Path
import argparse, json, re, subprocess

SKILL = Path('/app/.agents/plugins/kimi-pdf/skills/kimi-pdf')
CSS = r'''
@page { size: A4; margin: 20mm 18mm 20mm 20mm; @top-center { content: string(doctitle); font-size: 8pt; color:#66717a; } @bottom-center { content: counter(page); font-size:9pt; color:#66717a; } }
@page :first { margin:0; @top-center{content:none} @bottom-center{content:none} }
*{box-sizing:border-box} body{margin:0;padding:0;color:#27333c;background:white;font-family:Georgia,"Noto Serif CJK SC","Noto Serif SC",serif;font-size:10.5pt;line-height:1.68;text-align:justify;text-align-last:left;string-set:doctitle ""}
.cover{width:210mm;height:297mm;margin:0;position:relative;overflow:hidden;page-break-after:always;background:#f4f2ec}
.cover:before{content:"";position:absolute;left:0;top:0;width:18mm;height:297mm;background:#173f5f}.cover:after{content:"";position:absolute;left:18mm;top:0;width:2mm;height:297mm;background:#2a9d8f}
.cover-content{position:absolute;left:38mm;right:22mm;top:54mm}.eyebrow{font-family:Arial,"Noto Sans CJK SC",sans-serif;font-size:10pt;letter-spacing:1.2px;color:#2a9d8f;font-weight:700}.cover h1{font-family:Arial,"Noto Sans CJK SC",sans-serif;font-size:25pt;line-height:1.35;color:#173f5f;margin:18mm 0 12mm;border:0}.cover .sub{font-size:13pt;line-height:1.7;color:#4f5e68}.cover .meta{position:absolute;top:175mm;left:0;font-family:Arial,"Noto Sans CJK SC",sans-serif;font-size:10pt;line-height:2;color:#5b666e;border-top:1px solid #a8b0b5;padding-top:6mm;width:100%}
article{padding:0}h1{string-set:doctitle content();font-family:Arial,"Noto Sans CJK SC",sans-serif;font-size:19pt;line-height:1.4;color:#173f5f;border-bottom:2px solid #173f5f;padding-bottom:3mm;page-break-after:avoid}h2{font-family:Arial,"Noto Sans CJK SC",sans-serif;font-size:14.5pt;line-height:1.45;color:#173f5f;margin-top:8mm;border-left:3px solid #2a9d8f;padding-left:3mm;page-break-after:avoid}h3{font-family:Arial,"Noto Sans CJK SC",sans-serif;font-size:12pt;color:#245b73;margin-top:6mm;page-break-after:avoid}p{margin:0 0 4mm;orphans:2;widows:2}strong{color:#132f43}a{color:#184e77;text-decoration:none;word-break:break-all}table{border-collapse:collapse;width:100%;max-width:100%;margin:4mm 0 6mm;font-family:Arial,"Noto Sans CJK SC",sans-serif;font-size:8.3pt;line-height:1.45;table-layout:fixed}thead{display:table-header-group;border-top:1.5px solid #27333c;border-bottom:1px solid #27333c}tbody{border-bottom:1.5px solid #27333c}th,td{padding:2.1mm 1.5mm;vertical-align:top;word-break:break-word}th{text-align:left;background:#eef2f3;color:#173f5f}tr{page-break-inside:avoid}tbody tr:nth-child(even){background:#f7f8f8}figure{margin:5mm auto 7mm;max-width:100%;page-break-inside:avoid;text-align:center}figure img{display:block;width:100%;max-width:100%;height:auto;max-height:115mm;object-fit:contain}figcaption{font-family:Arial,"Noto Sans CJK SC",sans-serif;font-size:9pt;color:#5d6870;margin-top:2mm}ul,ol{margin-top:0;padding-left:6mm}li{margin-bottom:2mm}blockquote{border-left:3px solid #8ba1ad;margin:4mm 0;padding:2mm 4mm;background:#f4f6f7;color:#45545e}code{font-family:monospace;font-size:9pt;word-break:break-word;background:#f3f4f4;padding:0 1mm}.report-note{font-family:Arial,"Noto Sans CJK SC",sans-serif;font-size:9pt;color:#647079;border-top:1px solid #b7bec2;margin-top:8mm;padding-top:3mm}
'''
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('report_dir'); args=ap.parse_args()
    folder=Path(args.report_dir).resolve(); md=folder/'report.md'; meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
    text=md.read_text(encoding='utf-8')
    body=subprocess.run(['pandoc','-f','gfm','-t','html5',str(md)],check=True,capture_output=True,text=True).stdout
    body=re.sub(r'<p><img alt="([^"]*)" src="([^"]+)" /></p>',lambda m:f'<figure><img src="{m.group(2)}" alt="{m.group(1)}"><figcaption>{m.group(1)}</figcaption></figure>',body)
    body=re.sub(r'<p><img\s+src="([^"]+)"\s+alt="([^"]*)"\s*/></p>',lambda m:f'<figure><img src="{m.group(1)}" alt="{m.group(2)}"><figcaption>{m.group(2)}</figcaption></figure>',body)
    html=f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>{meta['title']}</title><style>{CSS}</style></head><body><section class="cover"><div class="cover-content"><div class="eyebrow">MEDRADAR · US MEDTECH DEEP RESEARCH 001-E</div><h1>{meta['title']}</h1><div class="sub">企业战略、产业前沿及技术投资研究<br>面向董事长、CTO、战略投资部与研发管理层</div><div class="meta">研究基准日：{meta['as_of']}<br>证据截止：{meta['evidence_cutoff']}<br>交付：Markdown · PDF · 来源清单 · 关键数据 · 监测信号 · 结构化元数据<br>独立研究分支：research/us-medtech-001-e</div></div></section><article>{body}</article></body></html>'''
    hp=folder/'report.html'; hp.write_text(html,encoding='utf-8')
    cmd=['node',str(SKILL/'scripts/html_to_pdf.js'),str(hp),'--output',str(folder/'report.pdf')]
    subprocess.run(cmd,check=True,cwd=folder)
    qa=folder/'pdf-qa'
    subprocess.run(['python3',str(SKILL/'scripts/pdf.py'),'inspect',str(folder/'report.pdf'),'-o',str(qa)],check=True,cwd=folder)
if __name__=='__main__': main()
