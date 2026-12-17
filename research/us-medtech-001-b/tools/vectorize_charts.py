#!/usr/bin/env python3
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
for cfg in sorted((ROOT/'assets').glob('*.json')):
    out=cfg.with_suffix('.svg')
    subprocess.run(['node',str(ROOT/'tools'/'render_echarts.js'),str(cfg),str(out)],check=True)
    print(out.name,out.stat().st_size)
for md in (ROOT/'reports').glob('R*/报告.md'):
    text=md.read_text('utf8').replace('.png)','.svg)')
    md.write_text(text,'utf8')
