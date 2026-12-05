#!/bin/bash
# 装旁路三件套，重启，验证：① 页面缓存被绕过（两次请求之间库变了也能对上）；② basis_check 不再误报 /radar。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/pages.py "$REL/medradar/radar/pages.py"
cp /tmp/freshness.py "$REL/medradar/radar/freshness.py"
cp /tmp/api.py "$REL/medradar/product/api.py"
chown medradar:medradar "$REL/medradar/radar/pages.py" "$REL/medradar/radar/freshness.py" "$REL/medradar/product/api.py"
systemctl restart medradar-radar-web >/dev/null 2>&1
sleep 14
echo "  服务: $(systemctl is-active medradar-radar-web)"
echo "  带自检头 /radar（应是最新数）:"
curl -s --max-time 180 -H 'X-Medradar-Selfcheck: 1' 'http://127.0.0.1:8791/radar' \
  | python3 -c "
import sys,re
t=sys.stdin.read()
for pat in (r'([\d,]+)\s*条观测', r'([\d,]+)\s*条后来变过'):
    m=re.search(pat, re.sub(r'<[^>]+>',' ',t))
    print('   ', pat, '→', m.group(1) if m else '?')"
echo "  不带头的同一页（走缓存）:"
curl -s --max-time 180 'http://127.0.0.1:8791/radar' | python3 -c "
import sys,re
t=sys.stdin.read()
m=re.search(r'([\d,]+)\s*条观测', re.sub(r'<[^>]+>',' ',t))
print('    ', m.group(1) if m else '?')"