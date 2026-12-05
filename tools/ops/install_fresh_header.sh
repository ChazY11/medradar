#!/bin/bash
# 装两个头的改动，重启，验证：① pages warm 恢复；② basis_check 仍是新鲜读。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/api107.py "$REL/medradar/product/api.py"
cp /tmp/bc107b.py "$REL/tools/basis_check.py"
chown medradar:medradar "$REL/medradar/product/api.py" "$REL/tools/basis_check.py"
systemctl restart medradar-radar-web >/dev/null 2>&1
sleep 14
echo "  /ops 两次（不带任何头，应当变热）:"
for i in 1 2 3; do
  curl -s -o /dev/null -w "    第 $i 次 %{time_total}s\n" --max-time 300 http://127.0.0.1:8791/ops
done
echo "  /ops 带新鲜头（每次重渲染）:"
for i in 1 2; do
  curl -s -o /dev/null -H 'X-Medradar-Fresh: 1' -w "    第 $i 次 %{time_total}s\n" --max-time 300 http://127.0.0.1:8791/ops
done
