#!/bin/bash
# 装上三处改动，重启，验证拆分那句渲染出来。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
for pair in "trials102.py:trials.py" "dv102.py:device_view.py" "pg102.py:pages.py"; do
  src="/tmp/${pair%%:*}"
  dst="$REL/medradar/radar/${pair##*:}"
  cp "$src" "$dst"
  chown medradar:medradar "$dst"
done
systemctl restart medradar-radar-web >/dev/null 2>&1
sleep 12
curl -s --max-time 180 -H 'X-Medradar-Selfcheck: 1' 'http://127.0.0.1:8791/device?query=70681490225747' \
  | python3 -c "
import sys, re, html
t = sys.stdin.read()
p = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)))
m = re.search(r'这 1,678 条里.{0,140}', p)
print('  ', m.group(0) if m else '（没有拆分行）')"
