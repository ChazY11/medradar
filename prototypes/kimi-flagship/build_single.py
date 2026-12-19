#!/usr/bin/env python3
"""Rebuild offline data.js and self-contained FARAWAVE HTML. Stdlib only."""
import base64, json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
data=json.loads((ROOT/'data.json').read_text(encoding='utf-8'))
payload=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</script>','<\\/script>')
(ROOT/'data.js').write_text(f'window.MEDRADAR_DATA = {payload};\n',encoding='utf-8')
html=(ROOT/'index.html').read_text(encoding='utf-8')
css=(ROOT/'styles.css').read_text(encoding='utf-8')
app=(ROOT/'app.js').read_text(encoding='utf-8')
favicon=base64.b64encode((ROOT/'assets'/'medradar-mark.svg').read_bytes()).decode('ascii')
html=html.replace('<link rel="icon" href="assets/medradar-mark.svg" type="image/svg+xml">',f'<link rel="icon" href="data:image/svg+xml;base64,{favicon}" type="image/svg+xml">')
html=html.replace('<link rel="stylesheet" href="styles.css">',f'<style>\n{css}\n</style>')
html=html.replace('<script src="data.js" defer></script>',f'<script>window.__MEDRADAR_SINGLE_FILE__=true;window.MEDRADAR_DATA={payload};</script>')
html=html.replace('<script src="app.js" defer></script>','')
html=html.replace('</body>',f'<script>\n{app}\n</script>\n</body>')
(ROOT/'MedRadar-FARAWAVE.html').write_text(html,encoding='utf-8')
print('Built data.js and MedRadar-FARAWAVE.html')
