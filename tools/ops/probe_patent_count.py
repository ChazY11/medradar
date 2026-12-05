#!/usr/bin/env python3
"""用页面自己的函数算这台器械的专利数，并打印归一化键与命中方式。"""
import sys

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar import patents_bulk  # noqa: E402
from medradar.radar.reference import UdiReference  # noqa: E402

ref = UdiReference("/srv/medradar/reference_slim.db")
company = ref.conn.execute(
    "SELECT company_name, brand_name FROM udi_device WHERE di = ? LIMIT 1",
    ("07613327672398",)).fetchone()
print("  注册表里的公司名/品牌:", company)
for name in (company[0], company[1]):
    if not name:
        continue
    key = patents_bulk._norm(name) if hasattr(patents_bulk, "_norm") else None
    result = patents_bulk.patents_for_assignee(ref, name, limit=5)
    print(f"    {name[:34]:<34} key={key!r} patents={result['patents']} "
          f"searched_for={result.get('searched_for')} method={result.get('method')}")
print("  该归一化键在表里的行:", ref.conn.execute(
    "SELECT organization, assignee_type, COUNT(*) FROM bulk_patent_assignee "
    "WHERE organization_norm = ? GROUP BY 1,2", (patents_bulk._norm(company[0]),)).fetchall())
ref.close()
