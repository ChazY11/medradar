#!/usr/bin/env python3
"""Create compact editable SVG figures from the reviewed asset metadata."""
from pathlib import Path
import ast, html
ROOT=Path(__file__).resolve().parents[1]
source=(ROOT/'tools/make_assets.py').read_text(encoding='utf-8')
tree=ast.parse(source)
meta={}
for node in tree.body:
    if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in {'ARCH','TIMELINES'}:
        meta[node.targets[0].id]=ast.literal_eval(node.value)
ARCH=meta['ARCH'];TIMELINES=meta['TIMELINES'];OUT=ROOT/'assets'
PALE='#F4F1EA';GREEN='#184D47';BLUE='#31688E';ORANGE='#C47F2A';INK='#263238';GREY='#6B7280'
def esc(x):return html.escape(str(x),quote=True)
def text(x,y,s,size=18,color=INK,anchor='middle',weight='400'):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="Noto Sans CJK SC, sans-serif" font-size="{size}" font-weight="{weight}" fill="{color}">{esc(s)}</text>'
def multiline(x,y,label,size=16,maxchars=12):
    parts=[]
    for segment in str(label).split('\n'):
        while len(segment)>maxchars:
            cut=max(segment.rfind('／',0,maxchars),segment.rfind(' ',0,maxchars))
            if cut<4:cut=maxchars
            parts.append(segment[:cut]);segment=segment[cut:]
        parts.append(segment)
    return '\n'.join(text(x,y+i*(size+5),p,size) for i,p in enumerate(parts))
def architecture(rid,data):
    title,nodes,note=data
    s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="600" viewBox="0 0 1200 600"><rect width="1200" height="600" fill="{PALE}"/>']
    s.append(text(50,65,title,30,GREEN,'start','700'))
    colors=[GREEN,BLUE,BLUE,ORANGE,GREEN]
    for i,label in enumerate(nodes):
        x=45+i*230
        s.append(f'<rect x="{x}" y="190" width="190" height="130" rx="12" fill="white" stroke="{colors[i]}" stroke-width="3"/>')
        s.append(multiline(x+95,245,label,16,13))
        if i<4:s.append(f'<path d="M{x+192}255h35m-10-10 10 10-10 10" fill="none" stroke="{GREY}" stroke-width="3"/>')
    s.append(text(50,390,'读图：箭头表示公开资料支持的功能链，不代表厂商未披露的物理布局。',16,INK,'start'))
    s.append(text(50,435,note,15,GREY,'start'))
    s.append(text(50,510,f'MedRadar · US MEDTECH 001-D · {rid}',14,GREY,'start'))
    return ''.join(s)+'</svg>'
def timeline(rid,events):
    s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="560" viewBox="0 0 1200 560"><rect width="1200" height="560" fill="{PALE}"/>']
    s.append(text(50,65,'研发与监管时间轴',30,GREEN,'start','700'))
    s.append(f'<path d="M90 285H1110" stroke="{GREY}" stroke-width="3"/>')
    for i,(date,label) in enumerate(events):
        x=90+i*255;y=170 if i%2==0 else 390
        s.append(f'<path d="M{x}285V{y+35 if y<285 else y-35}" stroke="{GREY}" stroke-width="2"/>')
        s.append(f'<circle cx="{x}" cy="285" r="9" fill="{ORANGE}"/>')
        s.append(text(x,y,date,19,GREEN,'middle','700'))
        s.append(multiline(x,y+35,label,15,18))
    s.append(text(50,510,'日期按 FDA 决定、论文或企业正式披露分别标注；产品代际不等于全部替代关系。',15,GREY,'start'))
    return ''.join(s)+'</svg>'
def distribution():
    labels=['放射科','心血管','神经','麻醉','胃肠／泌尿','血液','其他'];vals=[1230,154,73,30,27,22,78]
    s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="620" viewBox="0 0 1200 620"><rect width="1200" height="620" fill="{PALE}"/>']
    s.append(text(50,60,'FDA AI 器械主审专业分布（截至 2026-06）',28,GREEN,'start','700'))
    for i,(label,v) in enumerate(zip(labels,vals)):
        y=115+i*60;w=round(v/1230*760)
        s.append(text(170,y+20,label,17,INK,'end'));s.append(f'<rect x="190" y="{y}" width="{w}" height="32" fill="{GREEN if i==0 else BLUE}"/>');s.append(text(200+w,y+22,f'{v:,}',16,INK,'start'))
    s.append(text(50,575,'合计 1,614 条；放射科 1,230 条（76.2%）。来源：2026 年横断面研究。',16,GREY,'start'))
    return ''.join(s)+'</svg>'
for rid,data in ARCH.items():
    (OUT/f'{rid}-architecture.svg').write_text(architecture(rid,data),encoding='utf-8')
    (OUT/f'{rid}-timeline.svg').write_text(timeline(rid,TIMELINES[rid]),encoding='utf-8')
(OUT/'R09-distribution.svg').write_text(distribution(),encoding='utf-8')
print('compact svg',len(list(OUT.glob('*.svg'))))
