"""Three groups whose device business is filed under many legal names, and the two different ways to count them.

Programme rounds 64-66, the three-company assignment. Measured on the register:

    company         legal entities   devices    trial query keys
    美敦力 Medtronic        14        98,258    MEDTRONIC, COVIDIEN, SOFAMOR…
    强生 J&J                20        41,012    JOHNSON AND JOHNSON, DEPUY, ETHICON, BIOSENSE WEBSTER, CERENOVUS
    波士顿科学 BSC           4        12,862    BOSTON SCIENTIFIC

Two facts make a single "company total" dishonest, and this module exists to keep them apart:

1. **The register has no group.** FDA files each legal entity separately with its own DUNS, its own submissions and its own device list. Adding them
   is a **name-family** aggregation made here, not a legal fact - so the page says so, and shows the entities side by side instead of only a sum.
2. **Trials are not attributed to legal entities.** A study's sponsor is written as "Medtronic", never "MEDTRONIC SOFAMOR DANEK, INC.", and the trial
   table is keyed by the **search name** used to find it. So trial counts are grouped by query key, never by entity name - a per-entity trial number
   computed from the register name would be zero for the companies that actually file the devices, which reads as "no research" and is false.

Everything here is a query over the live store; nothing is cached beyond the page's own TTL.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Group:
    key: str                 # what a reader types, in Chinese
    label: str               # what the page calls it
    english: str             # the name a reader will recognise
    entity_patterns: tuple[str, ...]   # SQL LIKE patterns over udi_device.company_name
    query_keys: tuple[str, ...]        # trial query keys, as stored in `trial_query_total`
    note: str = ""


GROUPS: tuple[Group, ...] = (
    Group(
        key="美敦力",
        label="美敦力",
        english="Medtronic",
        entity_patterns=("%MEDTRONIC%", "%COVIDIEN%"),
        query_keys=("MEDTRONIC", "MEDTRONIC VASCULAR", "MEDTRONIC SOFAMOR DANEK", "COVIDIEN"),
        note="Covidien 自 2015 年起属于美敦力，注册表里仍按原法人分别登记。",
    ),
    Group(
        key="强生",
        label="强生",
        english="Johnson & Johnson",
        entity_patterns=("%DEPUY%", "%ETHICON%", "%BIOSENSE%", "%CERENOVUS%", "%JOHNSON%", "%MENTOR%"),
        query_keys=("JOHNSON AND JOHNSON", "DEPUY", "DEPUY SYNTHES", "ETHICON", "BIOSENSE WEBSTER", "CERENOVUS"),
        note="Janssen 是制药板块，不在器械注册表里；这里只有器械相关法人。",
    ),
    Group(
        key="波士顿科学",
        label="波士顿科学",
        english="Boston Scientific",
        entity_patterns=("%BOSTON SCIENTIFIC%",),
        query_keys=("BOSTON SCIENTIFIC", "BOSTON SCIENTIFIC NEUROMODULATION"),
        note="Guidant 的血管业务在 2006 年并入，注册表里仍有个别旧法人名。",
    ),
)


def by_key(text: str) -> Group | None:
    wanted = str(text or "").strip().lower()
    if not wanted:
        return None
    for group in GROUPS:
        if wanted in (group.key.lower(), group.label.lower(), group.english.lower()):
            return group
    return None


def _entities(store, group: Group) -> list[dict[str, Any]]:
    """Every legal entity whose registered name matches, with its device count."""
    condition = " OR ".join("UPPER(company_name) LIKE ?" for _ in group.entity_patterns)
    rows = store.conn.execute(
        f"SELECT company_name, COUNT(*) AS devices FROM udi_device WHERE {condition} GROUP BY 1",
        group.entity_patterns).fetchall()
    out = [{"name": str(name), "devices": int(devices or 0)} for name, devices in rows]
    out.sort(key=lambda item: -item["devices"])
    return out


def _queries(store, group: Group) -> list[dict[str, Any]]:
    """Trial coverage per **search name**, with what the register says exists and what we hold."""
    out: list[dict[str, Any]] = []
    for key in group.query_keys:
        try:
            total_row = store.conn.execute(
                "SELECT reported, fetched FROM trial_query_total WHERE query_key = ?", (key,)).fetchone()
        except Exception:  # noqa: BLE001 - an older store without the table still renders
            total_row = None
        reported = int(total_row[0] or 0) if total_row else 0
        fetched_rows = int(total_row[1] or 0) if total_row else 0
        try:
            studies = int(store.conn.execute(
                "SELECT COUNT(DISTINCT nct_id) FROM trial WHERE query_key = ?", (key,)).fetchone()[0] or 0)
        except Exception:  # noqa: BLE001
            studies = 0
        if not reported and not studies:
            continue
        out.append({"key": key, "reported": reported, "fetched": fetched_rows, "studies": studies,
                    "complete": bool(reported and fetched_rows >= reported)})
    out.sort(key=lambda item: -item["studies"])
    return out


def summary(store, group: Group) -> dict[str, Any]:
    """The numbers the group page prints, each with the base it is counted on."""
    entities = _entities(store, group)
    queries = _queries(store, group)
    devices = sum(item["devices"] for item in entities)
    studies = sum(item["studies"] for item in queries)
    reported = sum(item["reported"] for item in queries)
    return {
        "group": group,
        "entities": entities,
        "queries": queries,
        "devices": devices,
        "entities_count": len(entities),
        "studies": studies,
        "reported": reported,
        "complete_keys": sum(1 for item in queries if item["complete"]),
        "available": bool(entities or queries),
    }
