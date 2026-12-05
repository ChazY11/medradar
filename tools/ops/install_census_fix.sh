#!/bin/bash
# 装上新的 number_census.py 并复跑 census。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/nc100.py "$REL/tools/number_census.py"
chown medradar:medradar "$REL/tools/number_census.py"
/srv/medradar/radar-venv/bin/python "$REL/tools/number_census_check.py" --root "$REL" 2>&1 | tail -3
