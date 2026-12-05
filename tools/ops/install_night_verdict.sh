#!/bin/bash
# 装上 night_verdict 的「正在跑」判定并验证。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/nv103.py "$REL/tools/night_verdict.py"
chown medradar:medradar "$REL/tools/night_verdict.py"
/srv/medradar/radar-venv/bin/python "$REL/tools/night_verdict.py" 2>&1 | head -3
echo "  退出码: $?"
