#!/bin/bash
# 装 pages.py（带库指纹缓存），重启，干净地量三次带自检头的请求。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/pages107.py "$REL/medradar/radar/pages.py"
chown medradar:medradar "$REL/medradar/radar/pages.py"
systemctl restart medradar-radar-web >/dev/null 2>&1
sleep 14
echo "  服务: $(systemctl is-active medradar-radar-web)"
echo "  带自检头（应当是「新鲜渲染但复用库指纹缓存」）:"
for i in 1 2 3; do
  curl -s -o /dev/null -H 'X-Medradar-Selfcheck: 1' -w "    第 $i 次 %{time_total}s\n" --max-time 180 http://127.0.0.1:8791/radar
done
echo "  不带自检头（走页面缓存）:"
for i in 1 2; do
  curl -s -o /dev/null -w "    第 $i 次 %{time_total}s\n" --max-time 180 http://127.0.0.1:8791/radar
done
