#!/usr/bin/env python3
"""核对 tc2 上的异地雷达库副本与生产的快照时刻是否自洽。"""
import sqlite3

path = "/srv/offsite/medradar/restore/radar.db"
c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
obs = c.execute("SELECT COUNT(*) FROM observation").fetchone()[0]
chg = c.execute("SELECT COUNT(*) FROM observation_change").fetchone()[0]
upd = c.execute("SELECT COUNT(*) FROM observation_change WHERE change_state='UPDATED'").fetchone()[0]
tables = [row[0] for row in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY 1")]
print(f"  observation {obs:,} · observation_change {chg:,} · UPDATED {upd:,}")
print(f"  表 {len(tables)} 张，含 spec_counts: {'spec_counts' in tables}")
print(f"  integrity_check: {c.execute('PRAGMA integrity_check').fetchone()[0]}")
c.close()
