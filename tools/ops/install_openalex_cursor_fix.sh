#!/bin/bash
# 装 openalex 游标修复，跑一次真实采集，看台账是否从此转好。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/oa_new.py "$REL/medradar/radar/adapters/openalex.py"
chown medradar:medradar "$REL/medradar/radar/adapters/openalex.py"
systemctl restart medradar-radar-web >/dev/null 2>&1
sleep 10

cd "$REL"
echo "  --- openalex 真实采集（生产台账）---"
timeout 600 /srv/medradar/radar-venv/bin/python -m medradar.radar.cli \
  --data-dir /srv/medradar/data/radar run --source openalex --limit 40 --max-requests 20 --no-ai 2>&1 \
  | grep -E "^\[openalex\]|openalex +OK|new and|failed" | head -6 | sed 's/^/    /'

echo "  --- 台账状态 ---"
/srv/medradar/radar-venv/bin/python - <<'PY'
import sqlite3
conn = sqlite3.connect("file:/srv/medradar/data/radar/radar.db?mode=ro", uri=True)
row = conn.execute("SELECT consecutive_failures, last_success_check_at, last_run_outcome, observations_total FROM source_state WHERE source_id='openalex'").fetchone()
print(f"    连续失败={row[0]} · 最近成功={row[1]} · 结果={row[2]}")
obs = conn.execute("SELECT COUNT(*), MAX(ingested_at) FROM observation WHERE source='openalex'").fetchone()
print(f"    观测 {obs[0]:,} 条 · 最近入库 {obs[1]}")
conn.close()
PY
