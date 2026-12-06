#!/bin/bash
# 装 count_units 缓存，重启，量 /ops 新鲜渲染三次（第一次冷，后两次应显著更快）。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/pages108.py "$REL/medradar/radar/pages.py"
chown medradar:medradar "$REL/medradar/radar/pages.py"
systemctl restart medradar-radar-web >/dev/null 2>&1
sleep 14
echo "  /ops 带新鲜头（每次真渲染，但库侧计数走指纹缓存）:"
for i in 1 2 3; do
  out=$(curl -s -o /dev/null -H 'X-Medradar-Fresh: 1' -w '%{time_total}' --max-time 300 http://127.0.0.1:8791/ops)
  echo "    第 $i 次 ${out}s"
done
