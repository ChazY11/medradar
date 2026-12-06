#!/bin/bash
# 部署分层与对手方修复，重扫含 1.01 的企业，清理无对手方的旧 licensing 行，度量前后差异。
set -uo pipefail
REL=/srv/medradar/radar/releases/intel-v4-202611231850
cp /tmp/ex3.py "$REL/medradar/intelligence/events/extract.py"
cp /tmp/sce6.py "$REL/tools/ops/scan_commercial_events.py"
chown medradar:medradar "$REL/medradar/intelligence/events/extract.py" "$REL/tools/ops/scan_commercial_events.py"
cd "$REL"

echo "  --- 修复前基线 ---"
/srv/medradar/radar-venv/bin/python - <<'PY'
import json, sqlite3
conn = sqlite3.connect("file:/srv/medradar/data/radar/radar.db?mode=ro", uri=True)
rows = conn.execute("SELECT event_type, extra_json, entities_json FROM intel_event WHERE source_id='sec_edgar' AND event_type='licensing'").fetchall()
with_party = sum(1 for _, ex, ents in rows if any(e.get("role") == "counterparty" for e in json.loads(ents or "[]")))
print(f"    licensing {len(rows)} 条 · 有对手方 {with_party} 条")
conn.close()
PY

echo "  --- 重扫（40 家，since 2026-01-01）---"
PYTHONPATH="$REL" timeout 2400 /srv/medradar/radar-venv/bin/python tools/ops/scan_commercial_events.py \
  --watchlist --since 2026-01-01 --limit 12 --store /srv/medradar/data/radar/radar.db 2>&1 \
  | grep -E "合计|事件库|新增" | head -4 | sed 's/^/    /'

echo "  --- 清理被新行取代的旧 licensing 行（同企业同日、无对手方、且已有带对手方的对应行）---"
/srv/medradar/radar-venv/bin/python - <<'PY'
import json, sqlite3
conn = sqlite3.connect("/srv/medradar/data/radar/radar.db", timeout=60)
rows = conn.execute("SELECT event_id, title, event_date, entities_json, extra_json FROM intel_event WHERE source_id='sec_edgar'").fetchall()
with_party = {}
for eid, title, edate, ents, extra in rows:
    if any(e.get("role") == "counterparty" for e in json.loads(ents or "[]")):
        company = title.split(" 与 ")[0].strip()
        with_party[(company.lower(), edate)] = eid
stale = []
for eid, title, edate, ents, extra in rows:
    if any(e.get("role") == "counterparty" for e in json.loads(ents or "[]")):
        continue
    try:
        ex = json.loads(extra or "{}")
    except ValueError:
        ex = {}
    if "1.01" not in (ex.get("items") or ""):
        continue
    company = title.split(" · ")[0].strip()
    if (company.lower(), edate) in with_party:
        stale.append(eid)
for eid in stale:
    conn.execute("DELETE FROM intel_event WHERE event_id = ?", (eid,))
conn.commit()
print(f"    删除被取代的旧行 {len(stale)} 条")
print(f"    剩余 intel_event {conn.execute('SELECT COUNT(*) FROM intel_event').fetchone()[0]} 行")
conn.close()
PY

echo "  --- 修复后 ---"
/srv/medradar/radar-venv/bin/python - <<'PY'
import json, sqlite3
conn = sqlite3.connect("file:/srv/medradar/data/radar/radar.db?mode=ro", uri=True)
rows = conn.execute("SELECT event_type, extra_json, entities_json FROM intel_event WHERE source_id='sec_edgar' AND event_type='licensing'").fetchall()
with_party = sum(1 for _, ex, ents in rows if any(e.get("role") == "counterparty" for e in json.loads(ents or "[]")))
print(f"    licensing {len(rows)} 条 · 有对手方 {with_party} 条")
for _, ex, ents in rows[:3]:
    parties = [e.get("name") for e in json.loads(ents or "[]") if e.get("role") == "counterparty"]
    if parties:
        print(f"      对手方: {parties[0]}")
routine = conn.execute("SELECT COUNT(*) FROM intel_event WHERE extra_json LIKE '%\"routine\": true%'").fetchone()[0]
print(f"    标记为例行的事件 {routine} 条（可被下游过滤）")
conn.close()
PY
