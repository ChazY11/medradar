#!/usr/bin/env python3
"""器械页「批文」一栏的口径核实：`udi_premarket.device_key` 与 `udi_device.device_key` 是怎么对应的。"""
import sqlite3

c = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)

print("  --- 两边的 device_key 样例 ---")
for label, sql in (("udi_device", "SELECT device_key FROM udi_device WHERE device_key IS NOT NULL LIMIT 3"),
                   ("udi_premarket", "SELECT device_key FROM udi_premarket WHERE device_key IS NOT NULL LIMIT 3")):
    rows = c.execute(sql).fetchall()
    print(f"    {label}: {rows}")

print("  --- 能不能直接等值连上 ---")
n_join = c.execute("""
    SELECT COUNT(*) FROM udi_premarket p JOIN udi_device d ON d.device_key = p.device_key
""").fetchone()[0]
print(f"    等值连接行数: {n_join:,}")

print("  --- 有多少台器械至少有一条批文 ---")
n_dev = c.execute("""
    SELECT COUNT(DISTINCT d.device_key) FROM udi_premarket p JOIN udi_device d ON d.device_key = p.device_key
""").fetchone()[0]
print(f"    有批文的器械: {n_dev:,}")

print("  --- 有批文的器械里，挑一台看它的 K 号 ---")
row = c.execute("""
    SELECT d.device_key, d.di, d.brand_name, d.company_name, COUNT(*) n, GROUP_CONCAT(DISTINCT p.submission_number) ks
    FROM udi_premarket p JOIN udi_device d ON d.device_key = p.device_key
    WHERE d.di IS NOT NULL
    GROUP BY d.device_key ORDER BY n DESC LIMIT 3
""").fetchall()
for r in row:
    print(f"    {r[0]} · DI {r[1]} · {str(r[2])[:26]} · {str(r[3])[:24]} · 批文 {r[4]} 条 · {str(r[5])[:40]}")
c.close()
