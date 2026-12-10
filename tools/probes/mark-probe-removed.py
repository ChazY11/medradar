"""把探针行标记为 removed，并报告 EPO 车道的真实状态。"""

import sqlite3

DB = "/srv/medradar/data/radar/radar.db"
c = sqlite3.connect(DB, timeout=60)
try:
    n = c.execute(
        "UPDATE observation SET observation_status='removed' WHERE official_identifier='TEST-EP1'"
    ).rowcount
    c.commit()
    print(f"  标记 removed: {n} 行")
except sqlite3.IntegrityError as error:
    c.rollback()
    print(f"  标记也被拒: {error}")
c.close()

c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
status = c.execute(
    "SELECT observation_status FROM observation WHERE official_identifier='TEST-EP1'"
).fetchone()
print(f"  TEST-EP1 的 status: {status[0] if status else '（不存在）'}")
for row in c.execute(
    "SELECT observation_status, COUNT(*) FROM observation "
    "WHERE source='epo_publication_server' GROUP BY observation_status"
):
    print(f"  EPO {row[0]}: {row[1]}")
total = c.execute("SELECT COUNT(*) FROM observation").fetchone()[0]
print(f"  observation 总数: {total:,}")
c.close()
