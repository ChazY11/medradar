#!/bin/bash
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
echo "  --- 事件库日期格式 ---"
/srv/medradar/radar-venv/bin/python - <<'PY'
import sqlite3
conn = sqlite3.connect("file:/srv/medradar/data/radar/radar.db?mode=ro", uri=True)
compact = conn.execute("SELECT COUNT(*) FROM intel_event WHERE length(event_date) = 8").fetchone()[0]
total = conn.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]
print(f"    intel_event {total} 行 · 紧凑格式残留 {compact} 行")
for row in conn.execute("SELECT source_id, MIN(event_date), MAX(event_date) FROM intel_event GROUP BY 1 ORDER BY 1"):
    print(f"      {row[0]:<20} {row[1]} ~ {row[2]}")
conn.close()
PY
echo "  --- 自检里两个「说不了」分别是 ---"
timeout 900 /srv/medradar/radar-venv/bin/python "$REL/tools/selfcheck.py" 2>&1 | grep -E "说不了|SKIP|cannot" | head -6 | sed 's/^/    /'
