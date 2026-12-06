#!/bin/bash
# 装上 selfcheck 的一处修改并跑自检。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/sc111.py "$REL/tools/selfcheck.py"
chown medradar:medradar "$REL/tools/selfcheck.py"
timeout 900 /srv/medradar/radar-venv/bin/python "$REL/tools/selfcheck.py" --record > /tmp/sc.out 2>&1
grep -E "项检查" /tmp/sc.out | sed 's/^/  /'
grep -E "FAIL" /tmp/sc.out | sed 's/^/  /' || echo "  没有 FAIL"
