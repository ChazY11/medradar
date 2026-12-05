#!/bin/bash
# 装三处改动并验证「上限」提示在一台被截断的器械页上出现。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
for pair in "dv103.py:device_view.py" "pg103.py:pages.py" "trials103.py:trials.py"; do
  src="/tmp/${pair%%:*}"
  dst="$REL/medradar/radar/${pair##*:}"
  cp "$src" "$dst"
  chown medradar:medradar "$dst"
done
systemctl restart medradar-radar-web >/dev/null 2>&1
sleep 12
for DI in 07613327711608 ZB200001000; do
  echo "  === DI $DI ==="
  curl -s --max-time 180 -H 'X-Medradar-Selfcheck: 1' "http://127.0.0.1:8791/device?query=$DI" \
    | python3 -c "
import sys, re, html
t = sys.stdin.read()
p = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)))
m = re.search(r'这是一个上限，不是全部：.{0,130}', p)
print('   ', m.group(0) if m else '（没有上限提示）')
c = re.search(r'<b>([^<]*)</b><span>在研试验</span>', t)
print('    试验卡:', c.group(1) if c else '?')"
done
