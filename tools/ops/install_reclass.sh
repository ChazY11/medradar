#!/bin/bash
# 部署 1.01 类型改判，重扫，度量类型分布与对手方。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/sce7.py "$REL/tools/ops/scan_commercial_events.py"
chown medradar:medradar "$REL/tools/ops/scan_commercial_events.py"
cd "$REL"

echo "  --- 改判前：sec_edgar 类型分布 ---"
/srv/medradar/radar-venv/bin/python - <<'PY'
import sqlite3
conn = sqlite3.connect("file:/srv/medradar/data/radar/radar.db?mode=ro", uri=True)
for r in conn.execute("SELECT event_type, COUNT(*) FROM intel_event WHERE source_id='sec_edgar' GROUP BY 1 ORDER BY 2 DESC"):
    print(f"    {r[0]:<20} {r[1]}")
conn.close()
PY

echo "  --- 删除旧的 1.01 事件（它们是被误分类的那批，重扫会以正确类型重建）---"
/srv/medradar/radar-venv/bin/python - <<'PY'
import sqlite3
conn = sqlite3.connect("/srv/medradar/data/radar/radar.db", timeout=60)
cur = conn.execute("DELETE FROM intel_event WHERE source_id='sec_edgar' AND event_type IN ('licensing','investment') AND extra_json LIKE '%1.01%'")
print(f"    删除 {cur.rowcount} 行")
conn.commit()
conn.close()
PY

echo "  --- 重扫（40 家，since 2026-01-01）---"
PYTHONPATH="$REL" timeout 2400 /srv/medradar/radar-venv/bin/python tools/ops/scan_commercial_events.py \
  --watchlist --since 2026-01-01 --limit 12 --store /srv/medradar/data/radar/radar.db 2>&1 \
  | grep -E "合计|事件库|新增" | head -4 | sed 's/^/    /'

echo "  --- 改判后 ---"
/srv/medradar/radar-venv/bin/python - <<'PY'
import json, sqlite3
conn = sqlite3.connect("file:/srv/medradar/data/radar/radar.db?mode=ro", uri=True)
print(f"    intel_event {conn.execute('SELECT COUNT(*) FROM intel_event').fetchone()[0]} 行")
for r in conn.execute("SELECT event_type, COUNT(*) FROM intel_event WHERE source_id='sec_edgar' GROUP BY 1 ORDER BY 2 DESC"):
    print(f"      {r[0]:<20} {r[1]}")
rows = conn.execute("SELECT title, entities_json FROM intel_event WHERE extra_json LIKE '%1.01%'").fetchall()
parties = [e.get("name") for _, ents in rows for e in json.loads(ents or "[]") if e.get("role") == "counterparty"]
print(f"    1.01 类事件 {len(rows)} 条 · 有对手方 {len(parties)} 条")
for name in parties[:6]:
    print(f"      对手方: {name[:64]}")
conn.close()
PY
