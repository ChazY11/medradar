#!/bin/bash
# 装 /radar 台账计数缓存，重启，量 /radar 与整次 basis_check。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/pages109.py "$REL/medradar/radar/pages.py"
chown medradar:medradar "$REL/medradar/radar/pages.py"
systemctl restart medradar-radar-web >/dev/null 2>&1
sleep 14
echo "  /radar 带新鲜头三次（第一次冷，之后复用台账计数）:"
for i in 1 2 3; do
  out=$(curl -s -o /dev/null -H 'X-Medradar-Fresh: 1' -w '%{time_total}' --max-time 300 http://127.0.0.1:8791/radar)
  echo "    第 $i 次 ${out}s"
done
echo "  basis check:"
t0=$(date +%s%N)
/srv/medradar/radar-venv/bin/python "$REL/tools/basis_check.py" >/tmp/b109.out 2>&1
t1=$(date +%s%N)
echo "    $(( (t1-t0)/1000000 )) ms · $(head -1 /tmp/b109.out)"
