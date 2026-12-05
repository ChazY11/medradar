#!/usr/bin/env python3
"""为什么拆分行没出现：直接调 trial_history，看 own/group_other。"""
import sys

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar import device_view, trials  # noqa: E402
from medradar.radar.reference import UdiReference  # noqa: E402

ref = UdiReference("/srv/medradar/reference_slim.db")
row = ref.conn.execute(
    "SELECT device_key, di, brand_name, version_or_model, company_name, labeler_duns, product_codes"
    " FROM udi_device WHERE di = ? LIMIT 1", ("70681490225747",)).fetchone()
device = device_view.DeviceRef(
    device_key=row[0], di=row[1], brand_name=row[2], version_or_model=row[3],
    catalog_number=None, company_name=row[4], labeler_duns=row[5],
    product_codes=[row[6]], gmdn_name=None, publish_date=None, matched_by="di")
history = device_view.trial_history(ref, device)
print(f"  trials={history.trials} method={history.method}")
print(f"  own={history.own} group_other={history.group_other} unknown={history.unknown_sponsor}")
print("  with_dict:", history.to_dict().get("own"), history.to_dict().get("group_other"))

direct = trials.trials_for_sponsor(ref, "MEDTRONIC", limit=1, core=trials.normalise_sponsor("MEDTRONIC, INC."))
print("  直接调（core 已给）:", direct["trials"], direct.get("split"))
ref.close()
