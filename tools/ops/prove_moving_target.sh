#!/bin/bash
# 证明「移动靶」判定：检查器跑着的时候改一下库的 mtime，结果必须是「这轮数据在动」而不是 7 条假红。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/bc110.py "$REL/tools/basis_check.py"
chown medradar:medradar "$REL/tools/basis_check.py"

echo "  场景 A：跑的过程中把库 mtime 改掉"
/srv/medradar/radar-venv/bin/python "$REL/tools/basis_check.py" >/tmp/mv.out 2>&1 &
BOXED=$!
sleep 4
touch /srv/medradar/reference_slim.db
wait $BOXED
echo "    退出码: $?"
head -2 /tmp/mv.out | sed 's/^/    /'

echo "  场景 B：不动库，正常跑一次"
/srv/medradar/radar-venv/bin/python "$REL/tools/basis_check.py" >/tmp/mv2.out 2>&1
echo "    退出码: $?"
head -1 /tmp/mv2.out | sed 's/^/    /'
