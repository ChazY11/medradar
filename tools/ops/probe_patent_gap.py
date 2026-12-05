#!/usr/bin/env python3
"""看这台器械的 PatentHistory 到底把原因放在哪个字段。"""
import sys

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar import device_view  # noqa: E402
from medradar.radar.device_view import DeviceRef  # noqa: E402
from medradar.radar.reference import UdiReference  # noqa: E402

ref = UdiReference("/srv/medradar/reference_slim.db")
device = DeviceRef(device_key="di:70681490225747", di="70681490225747",
                   brand_name="PITON™ TRI-ADAPTOR", version_or_model="AC4002M",
                   catalog_number=None, company_name="MEDTRONIC, INC.",
                   labeler_duns="006261481", product_codes=["DTL"], gmdn_name=None,
                   publish_date=None, matched_by="di")
history = device_view.patent_history(ref, device) if hasattr(device_view, "patent_history") else None
if history is None:
    print("  没有 patent_history 函数，可用:", [n for n in dir(device_view) if "patent" in n])
else:
    print("  available:", history.available)
    print("  patents:", history.patents)
    print("  organization:", history.organization)
    print("  method:", history.method)
    print("  gap:", repr(history.gap))
    print("  to_dict:", history.to_dict())
ref.close()
