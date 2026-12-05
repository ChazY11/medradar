#!/bin/bash
# 把 /tmp 里的新版 pages.py 装进当前 release，重启并验证专利零值说明出现。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/pg100b.py "$REL/medradar/radar/pages.py"
chown medradar:medradar "$REL/medradar/radar/pages.py"
systemctl restart medradar-radar-web >/dev/null 2>&1
sleep 10
echo "  页面上「专利 0：」出现次数: $(curl -s --max-time 120 -H 'X-Medradar-Selfcheck: 1' 'http://127.0.0.1:8791/device?query=70681490225747' | grep -c '专利 0：')"
curl -s --max-time 120 -H 'X-Medradar-Selfcheck: 1' 'http://127.0.0.1:8791/device?query=70681490225747' \
  | python3 -c "
import sys, re, html
t = sys.stdin.read()
p = re.sub(r'<[^>]+>', ' ', t)
p = html.unescape(re.sub(r'\s+', ' ', p))
m = re.search(r'专利 0：.{0,90}', p)
print('  ', m.group(0) if m else '（没有）')"
