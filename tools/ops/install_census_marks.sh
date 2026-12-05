#!/bin/bash
# 装上 pages.py + number_census.py，重启，验证：
#   ① census 仍然 0 新增；
#   ② 被标记的格子确实从 census 视野里消失（用一台带标记的页面比对）。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/pg104.py "$REL/medradar/radar/pages.py"
chown medradar:medradar "$REL/medradar/radar/pages.py"
cp /tmp/nc100.py "$REL/tools/number_census.py"
chown medradar:medradar "$REL/tools/number_census.py"
systemctl restart medradar-radar-web >/dev/null 2>&1
sleep 12
echo "  页面上有 data-census 标记: $(curl -s --max-time 120 'http://127.0.0.1:8791/ops' | grep -c 'data-census')"
/srv/medradar/radar-venv/bin/python "$REL/tools/number_census_check.py" --root "$REL" 2>&1 | tail -2
