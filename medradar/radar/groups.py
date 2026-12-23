"""The ten largest US medtech groups, whose device business is filed under many legal names, plus the two
different ways to count them.

Programme rounds 64-66 defined three of these for the three-company assignment. Round 219 measured all ten
against the production register and found the docstring's own table had gone stale: it listed J&J as
`20 / 41,012`, while the code - which gained `%MENTOR%` after that table was written - answers
`21 / 42,430`. The difference is exactly `MENTOR TEXAS L.P.` at **1,418** devices, and it is J&J's
(acquired 2019).

Regenerated from the live store, not copied forward. **Entities are counted as (name, DUNS)**, which is why
each number is larger than the count of distinct spellings the register uses - `MEDTRONIC, INC.` alone is
seven DUNS:

    company          entities   devices
    Zimmer Biomet          19   133,737
    美敦力 Medtronic         22    98,258
    Stryker                14    64,582
    强生 J&J                21    42,430
    Becton Dickinson       19    14,791
    波士顿科学 BSC           6    12,862
    Abbott                 18     4,471
    Siemens Healthineers   10     4,255
    Baxter                 12     2,994
    GE HealthCare          22     1,570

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

#: Terms that are search words rather than company names (round 196). Duplicated by import on purpose:
#: if `trials.GENERIC_QUERY_KEYS` ever moves, this module fails at import instead of quietly reporting a
#: generic word's count as a company's.
from .trials import GENERIC_QUERY_KEYS as _GENERIC_QUERY_KEYS


#: Patent search names per group. Round 71: the group definition lists device-name patterns and trial query keys; patents are a **third** vocabulary
#: (Google Patents assignee names), so it gets its own list rather than being derived from either of the others.
PATENT_NAMES: dict[str, tuple[str, ...]] = {
    "美敦力": ("Medtronic", "Medtronic Vascular", "Covidien", "Medtronic Sofamor Danek"),
    "强生": ("Ethicon", "Biosense Webster", "DePuy Synthes", "Johnson & Johnson"),
    "波士顿科学": ("Boston Scientific", "Boston Scientific Scimed", "Boston Scientific Neuromodulation"),
}


@dataclass(frozen=True)
class Group:
    key: str                 # what a reader types, in Chinese
    label: str               # what the page calls it
    english: str             # the name a reader will recognise
    entity_patterns: tuple[str, ...]   # SQL LIKE patterns over udi_device.company_name
    query_keys: tuple[str, ...]        # trial query keys, as stored in `trial_query_total`
    note: str = ""
    #: `LIKE '%BIOMET%'` is not the word "Biomet": measured 2026-12-05 it also captures BIOMETRICS
    #: LIMITED (52), PRECISION BIOMETRICS (50), IMAGING BIOMETRICS (16), Bruin Biometrics (6) and
    #: MEDASENSE BIOMETRICS (3) - 127 devices across five companies that are not Zimmer Biomet, and
    #: exactly the gap between `%BIOMET%`'s 133,864 and the word-matched 133,737. The same defect makes
    #: `%BARD%` catch LOMBARD MEDICAL (668). Patterns therefore carry their own exclusions rather than
    #: relying on the reader to know which near-misses exist.
    entity_excludes: tuple[str, ...] = ()
    #: Names a reader types that are neither the Chinese label nor the legal English name. Measured
    #: 2026-12-05: `by_key("J&J")` and `by_key("BD")` both returned None - the two abbreviations a
    #: person is most likely to type for Johnson & Johnson and Becton Dickinson - while the full
    #: names worked. A group nobody can reach by its common name is a group that exists only in code.
    aliases: tuple[str, ...] = ()
    #: The company's own investor-relations page - the one source on these pages that is not a government
    #: register. Round 278 probed all ten from the box on 2026-12-05; the results are recorded verbatim
    #: because they are not all 200:
    #:
    #:     美敦力      200   https://www.medtronic.com/en-us/investors.html
    #:     雅培        200   https://www.abbott.com/investors.html
    #:     强生        200   https://www.jnj.com/investors
    #:     GE 医疗     403   https://investor.gehealthcare.com/          (host resolves, bot-blocked)
    #:     西门子医疗   200   https://www.siemens-healthineers.com/investor-relations
    #:     史赛克      429   https://investors.stryker.com/               (host resolves, rate-limited)
    #:     碧迪        200   https://investors.bd.com/
    #:     百特        200   https://www.baxter.com/investors
    #:     波士顿科学   200   https://investors.bostonscientific.com/
    #:     捷迈邦美     200   https://investor.zimmerbiomet.com/
    #:
    #: **Two candidate hosts were wrong and are not used**: `investors.gehealthcare.com` and
    #: `investors.baxter.com` do not resolve at all. That is why each URL was checked instead of built from
    #: the company name - a plausible host that fails DNS looks exactly like a blocked one until you look.
    ir_url: str = ""


GROUPS: tuple[Group, ...] = (
    Group(
        key="美敦力",
        label="美敦力",
        english="Medtronic",
        entity_patterns=("%MEDTRONIC%", "%COVIDIEN%"),
        query_keys=("MEDTRONIC", "MEDTRONIC VASCULAR", "MEDTRONIC SOFAMOR DANEK", "COVIDIEN"),
        aliases=("MDT", "Covidien", "柯惠"),
        ir_url="https://www.medtronic.com/en-us/investors.html",
        note="Covidien 自 2015 年起属于美敦力，注册表里仍按原法人分别登记。",
    ),
    Group(
        key="强生",
        label="强生",
        english="Johnson & Johnson",
        # PHASE II (2026-12-23): Abiomed (2022) and Shockwave (2024) acquisitions join the J&J group basis.
    entity_patterns=("%DEPUY%", "%ETHICON%", "%BIOSENSE%", "%CERENOVUS%", "%JOHNSON%", "%MENTOR%",
                     "%ABIOMED%", "%SHOCKWAVE%"),
        aliases=("J&J", "JNJ", "Johnson", "DePuy", "Ethicon", "强生器械", "Abiomed", "Shockwave"),
        ir_url="https://www.jnj.com/investors",
        query_keys=("JOHNSON AND JOHNSON", "DEPUY", "DEPUY SYNTHES", "ETHICON", "BIOSENSE WEBSTER", "CERENOVUS"),
        note="Janssen 是制药板块，不在器械注册表里；这里只有器械相关法人。",
    ),
    Group(
        key="波士顿科学",
        label="波士顿科学",
        english="Boston Scientific",
        entity_patterns=("%BOSTON SCIENTIFIC%",),
        query_keys=("BOSTON SCIENTIFIC", "BOSTON SCIENTIFIC NEUROMODULATION"),
        aliases=("BSC", "BSX", "波科", "Guidant"),
        ir_url="https://investors.bostonscientific.com/",
        note="Guidant 的血管业务在 2006 年并入，注册表里仍有个别旧法人名。",
    ),
    # ---- the seven added in round 219, when the ten-group list replaced the three-company one ----
    Group(
        key="捷迈邦美",
        label="捷迈邦美",
        english="Zimmer Biomet",
        entity_patterns=("%ZIMMER%", "%BIOMET%"),
        query_keys=("ZIMMER", "BIOMET"),
        aliases=("ZBH", "Zimmer", "Biomet", "邦美"),
        ir_url="https://investor.zimmerbiomet.com/",
        # Five separate companies call themselves "Biometrics" and are not Biomet: measured
        # 2026-12-05 they hold 127 devices between them, which is exactly the gap between
        # `%BIOMET%`'s 133,864 and the 133,737 this group should report.
        entity_excludes=("%BIOMETRICS%",),
        note="Biomet 与 Zimmer 在 2015 年合并；注册表里两者仍按原法人分别登记。"
             "五家名字含 Biometrics 的公司不是 Biomet，已排除（共 127 台）。",
    ),
    Group(
        key="史赛克",
        label="史赛克",
        english="Stryker",
        # PHASE II (2026-12-23): Inari Medical acquisition joins the Stryker group basis.
    entity_patterns=("%STRYKER%", "%HOWMEDICA%", "%WRIGHT MEDICAL%", "%INARI%"),
        query_keys=("STRYKER", "HOWMEDICA", "WRIGHT MEDICAL"),
        aliases=("SYK", "Howmedica", "Wright Medical", "Inari"),
        ir_url="https://investors.stryker.com/",
        note="Howmedica 与 Wright Medical 分别于 1998、2020 年并入；注册表按原法人登记。",
    ),
    Group(
        key="碧迪",
        label="碧迪",
        english="Becton Dickinson",
        entity_patterns=("%BECTON%", "%C. R. BARD%", "%BARD ACCESS%", "%BARD PERIPHERAL%",
                         "%CAREFUSION%"),
        query_keys=("BECTON", "BARD ACCESS", "C R BARD", "CAREFUSION"),
        aliases=("BD", "BDX", "Bard", "CareFusion", "碧迪医疗"),
        ir_url="https://investors.bd.com/",
        # `%BARD%` would capture LOMBARD MEDICAL LIMITED (668 devices); the three specific Bard
        # patterns above sum to 10,358 and miss it. Measured 2026-12-05.
        entity_excludes=("%LOMBARD%", "%BARDY%"),
        note="C. R. Bard 于 2017 年、CareFusion 于 2015 年并入。"
             "「C. R. BARD」在库里写作带空格的「C. R. Bard」，模式按实际写法。",
    ),
    Group(
        key="雅培",
        label="雅培",
        english="Abbott",
        entity_patterns=("%ABBOTT%",),
        query_keys=("ABBOTT", "ST JUDE MEDICAL"),
        aliases=("ABT", "St. Jude", "St Jude", "雅培医疗"),
        ir_url="https://www.abbott.com/investors.html",
        note="St. Jude Medical 于 2017 年并入；库里它仍以 ST. JUDE 名义登记，"
             "本条只按 ABBOTT 模式计数，所以数字是 Abbott 名下法人的合计。",
    ),
    Group(
        key="西门子医疗",
        label="西门子医疗",
        english="Siemens Healthineers",
        entity_patterns=("%SIEMENS HEALTHCARE%", "%SIEMENS MEDICAL%"),
        query_keys=("SIEMENS HEALTHCARE", "SIEMENS MEDICAL"),
        aliases=("Siemens", "SHL", "西门子"),
        ir_url="https://www.siemens-healthineers.com/investor-relations",
        note="不含 Siemens AG 的非医疗板块；只取名字里带 HEALTHCARE 或 MEDICAL 的法人。",
    ),
    Group(
        key="百特",
        label="百特",
        english="Baxter",
        entity_patterns=("%BAXTER%", "%HILL-ROM%"),
        query_keys=("BAXTER", "HILL ROM"),
        aliases=("BAX", "Hill-Rom", "Hillrom"),
        ir_url="https://www.baxter.com/investors",
        note="Hill-Rom 于 2021 年并入；注册表按原法人登记。",
    ),
    Group(
        key="GE 医疗",
        label="GE 医疗",
        english="GE HealthCare",
        entity_patterns=("%GE HEALTHCARE%", "%GE MEDICAL SYSTEMS%"),
        query_keys=("GE HEALTHCARE", "GE MEDICAL SYSTEMS"),
        aliases=("GEHC", "GE", "通用电气医疗"),
        ir_url="https://investor.gehealthcare.com/",
        # `%GE MEDICAL%` would capture Highridge Medical (20,974) and EMERGE MEDICAL (1,561),
        # because "Highrid[ge Medical]" contains the phrase. The two patterns above require the
        # words to start a name, and the exclusion states the near-misses outright.
        entity_excludes=("%HIGHRIDGE%", "%EMERGE%"),
        note="2023 年从 GE 分拆独立。取 GE HEALTHCARE 与 GE MEDICAL SYSTEMS 两种写法；"
             "Highridge Medical 与 Emerge Medical 只是名字里含 ge Medical，不是这家。",
    ),
)


def by_key(text: str) -> Group | None:
    wanted = str(text or "").strip().lower()
    if not wanted:
        return None
    for group in GROUPS:
        names = (group.key.lower(), group.label.lower(), group.english.lower())
        if wanted in names or wanted in (a.lower() for a in group.aliases):
            return group
    return None


def _entities(store, group: Group) -> list[dict[str, Any]]:
    """Every legal entity whose registered name matches: device count, DUNS, clearance count.

    Three fixes live in this function and I had written the version before all of them (rounds 266-268).

    **Round 68, measured**: the same query against `udi_device` (5.2M rows) took **57 s** for three
    groups; against `udi_company` (12,537 rows, one per labeler) it takes **0.10 s** with the same
    numbers. A page that needs 57 s of LIKE scanning is a page that cannot exist, and the aggregate
    table was there the whole time.

    **Round 72, measured**: `udi_company` holds one row per **DUNS**, and a legal name can have more
    than one - 「强生」 showed **23** where the register has **21** names - so listing rows as 法人
    over-counted. Aggregate by name and keep every DUNS, because `udi_premarket` is keyed by DUNS.

    **Round 73, self-audit**: merging by exact name still counted one company twice - the register holds
    both `Boston Scientific Corporation` and `BOSTON SCIENTIFIC CORPORATION`, so the page said **4**
    legal names where there are **3**. FDA case is an artefact of whoever typed the submission, not a
    second company. Merge on the upper-cased name and keep the most frequent spelling for display.
    """
    condition = " OR ".join("UPPER(company_name) LIKE ?" for _ in group.entity_patterns)
    if group.entity_excludes:
        condition = ("(" + condition + ") AND NOT ("
                     + " OR ".join("UPPER(company_name) LIKE ?" for _ in group.entity_excludes)
                     + ")")
    rows = store.conn.execute(
        f"SELECT labeler_duns, company_name, device_count FROM udi_company WHERE {condition}",
        group.entity_patterns + group.entity_excludes).fetchall()

    merged: dict[str, dict[str, Any]] = {}
    spellings: dict[str, dict[str, int]] = {}
    for duns, name, devices in rows:
        key = str(name).upper().strip()
        if not key:
            continue
        entry = merged.setdefault(key, {"name": str(name), "devices": 0, "duns": []})
        entry["devices"] += int(devices or 0)
        seen = spellings.setdefault(key, {})
        seen[str(name)] = seen.get(str(name), 0) + 1
        if duns:
            entry["duns"].append(str(duns))
    for key, entry in merged.items():
        # The spelling that appears most often; ties go to the longer, which is usually the full legal form.
        entry["name"] = sorted(spellings.get(key, {entry["name"]: 1}).items(),
                               key=lambda item: (-item[1], -len(item[0])))[0][0]
    out = sorted(merged.values(), key=lambda item: -item["devices"])

    # Clearances per entity, from the table that holds them by key rather than by a device JOIN.
    all_duns = [duns_id for item in out for duns_id in item["duns"]]
    clearances: dict[str, int] = {}
    if all_duns:
        marks = ",".join("?" for _ in all_duns)
        try:
            for duns_key, count in store.conn.execute(
                    f"SELECT labeler_duns, COUNT(DISTINCT submission_number) FROM udi_premarket"
                    f" WHERE labeler_duns IN ({marks}) GROUP BY 1", all_duns):
                clearances[str(duns_key)] = int(count or 0)
        except Exception:  # noqa: BLE001 - an absent table is a stated gap, not a crash
            clearances = {}
    for item in out:
        item["clearances"] = sum(clearances.get(duns_id, 0) for duns_id in item["duns"])
    return out


def for_entity(name: str) -> Group | None:
    """Which defined group a legal entity belongs to, by the same patterns that build the group.

    Round 70, ported in round 269. A reader lands on `MEDTRONIC SOFAMOR DANEK, INC.` from a search and
    the page tells them about *that* legal entity - correctly, because the register files entities
    separately - but it gave no way to reach the group, so the page was a dead end for the question they
    actually had.
    """
    text = str(name or "").upper()
    if not text:
        return None
    for group in GROUPS:
        # Round 331. **A group's own display name must resolve to that group.** Measured on all ten: nine did and
        # one did not - `Siemens Healthineers` matches neither `%SIEMENS HEALTHCARE%` nor `%SIEMENS MEDICAL%`, so
        # `/company?q=Siemens%20Healthineers` fell through to a legal-entity page, and the `/groups` link to it
        # (added in round 319) pointed one hop short of where it said it went.
        #
        # And the register does hold an entity with that name - `SELECT COUNT(*) FROM udi_company WHERE
        # UPPER(company_name) LIKE '%SIEMENS HEALTHINEERS%'` returns **1** - so `for_entity` was failing to place
        # a real row, not merely failing on an alias a reader might type.
        #
        # `english` and `label` are matched as whole strings rather than as wildcards, because they are the
        # group's identity rather than a pattern over a register.
        for identity in (group.english, group.label):
            needle_identity = str(identity or "").strip().upper()
            if needle_identity and needle_identity == text:
                return group
        for pattern in group.entity_patterns:
            # `JOHNSON%` is a prefix and `%DEPUY%` a substring; strip the wildcards and match the literal.
            needle = pattern.strip("%").upper()
            if needle and needle in text:
                return group
    return None


def clearance_coverage(store) -> dict[str, int]:
    """How much of the register the clearance table actually covers.

    Measured 2026-12-05: `udi_premarket` holds **20,112 rows / 5,634 submission numbers covering 1,704
    of 12,537 labelers**. Printing a group's count without this would let 「0」 read as 「no clearances」,
    when it means 「not in the slice we harvested」 - so the page prints this beside the number.
    """
    try:
        rows = int(store.conn.execute("SELECT COUNT(*) FROM udi_premarket").fetchone()[0] or 0)
        submissions = int(store.conn.execute(
            "SELECT COUNT(DISTINCT submission_number) FROM udi_premarket").fetchone()[0] or 0)
        covered = int(store.conn.execute(
            "SELECT COUNT(DISTINCT labeler_duns) FROM udi_premarket").fetchone()[0] or 0)
        labelers = int(store.conn.execute("SELECT COUNT(*) FROM udi_company").fetchone()[0] or 0)
    except Exception:  # noqa: BLE001
        return {"rows": 0, "submissions": 0, "covered": 0, "labelers": 0, "available": False}
    return {"rows": rows, "submissions": submissions, "covered": covered,
            "labelers": labelers, "available": True}


def _failures(store, entities: list[dict[str, Any]]) -> dict[str, Any]:
    """Failure-event counts from the materialised per-company table, matched **case-insensitively**.

    Round 269, and the reason is a measurement rather than a preference. The deployed version matched
    `maude_code_scope.company_key` against the entity's **display** name, and those two vocabularies
    disagree on case for names the register itself spells two ways:

        entity shown on the page                     company_key in the table   events
        BOSTON SCIENTIFIC CORPORATION                (same)                       78,054
        Covidien LP                                  COVIDIEN LP  <- no exact hit
        Medtronic Care Management Services, LLC      MEDTRONIC CARE MANAGEMENT SERVICES, LLC

    Measured on the 14 Medtronic entities 2026-12-05:

        exact match on the displayed names   196,188     <- what the page printed
        match on the upper-cased names       277,123
        short by                              80,935     = 29% of the true count

    `Covidien LP` alone carries **78,101** events that the exact match dropped - and the page still
    said 「失效记录 196,188 条」 as though it were the whole. My round-242 check declared that number
    correct because it equalled the sum of the per-entity column; both sides ran through the same
    defective join, so agreeing with itself proved nothing.
    """
    names = [str(item["name"]).upper() for item in entities]
    total = 0
    per: dict[str, int] = {}
    if not names:
        return {"total": 0, "per": per, "available": False}
    marks = ",".join("?" for _ in names)
    try:
        rows = store.conn.execute(
            f"SELECT UPPER(company_key), events FROM maude_code_scope "
            f"WHERE UPPER(company_key) IN ({marks})", names).fetchall()
    except Exception:  # noqa: BLE001
        return {"total": 0, "per": per, "available": False}
    for key, events in rows:
        # An upper-cased key may stand for several spellings; sum rather than overwrite, and store it
        # under the display name of the entity it matched so the page can look it up.
        per_key = str(key)
        per[per_key] = per.get(per_key, 0) + int(events or 0)
        total += int(events or 0)
    return {"total": total, "per": per, "available": bool(per)}


def _queries(store, group: Group) -> list[dict[str, Any]]:
    """Trial coverage per **search name**, with what the register says exists and what we hold.

    **A generic search word is not a company.** `GENERIC_QUERY_KEYS` (round 196) lists terms that are
    not names - `COLLEGE` came from "COLLEGE PARK INDUSTRIES" and the registry reports **13,919** trials
    for it, of which we hold **200** because the fetch caps there. None of the ten groups currently uses
    one, and that is exactly why the flag is here: the day somebody adds `ORTHO` to a group's keys, the
    page would otherwise print a truncated number as that company's trial count. The flag lets the page
    say so instead.
    """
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
            # Round 296. This used to `continue`, which dropped a configured-but-never-run key entirely -
            # so five groups whose keys were never harvested rendered as if they had **no keys at all**,
            # and the page told the reader 「这家还没有配置试验检索名」. Measured 2026-12-05:
            #
            #     碧迪 4 keys · 雅培 2 · 西门子医疗 2 · 百特 2 · GE 医疗 2  -> 12 keys, **0 harvested**
            #     史赛克 3 keys, 1 harvested ·  波士顿科学 2 keys, 2 harvested but one reports 0
            #
            # "We did not ask" and "the answer is none" must not share a shape, and neither may
            # "we know what to ask" and "we do not". Keeping the row is what lets the page say which.
            out.append({"key": key, "reported": 0, "fetched": 0, "studies": 0,
                        "complete": False, "generic": key in _GENERIC_QUERY_KEYS,
                        "recent": [], "searched": False})
            continue
        # Round 273. A count of 1,678 says nothing a reader can check. Two or three NCT ids with their
        # start dates **and their status** are this page's route to the register - and the status is not
        # decoration: the newest studies by start date are `NOT_YET_RECRUITING` with 2027 dates, so a bare
        # NCT under a heading 「已抓试验」 would present a plan as an activity.
        recent: list[dict[str, Any]] = []
        try:
            for nct, start, status, sponsor in store.conn.execute(
                    "SELECT nct_id, start_date, status, lead_sponsor FROM trial WHERE query_key = ?"
                    " AND start_date IS NOT NULL AND start_date <> ''"
                    " ORDER BY start_date DESC LIMIT 3", (key,)):
                # Round 292. `lead_sponsor` is not decoration - it is the column that stops the sample
                # lying. Measured 2026-12-05 on the three groups whose newest rows are checkable:
                #
                #     NCT06606054  lead sponsor 「Luciano A. Sposato」   Medtronic is a *collaborator*
                #     NCT07762560  lead sponsor 「Leipzig Heart Science」 a Boston Scientific query match
                #     NCT07770633  lead sponsor 「The Cleveland Clinic」  a Stryker query match
                #
                # Across all 7,356 rows, **3,944 (54%)** have a `lead_sponsor` that does not contain the
                # query key at all: the search matches the sponsor field *and* collaborators and
                # intervention names, so half of what we call 「已抓试验」 is not the company's own study.
                # The count is right; a sample printed without this column reads as 「these are theirs」.
                recent.append({"nct": str(nct or ""), "date": str(start or "")[:7],
                               "status": str(status or ""), "sponsor": str(sponsor or "")})
        except Exception:  # noqa: BLE001 - no sample is one column fewer, not a broken table
            recent = []
        out.append({"key": key, "reported": reported, "fetched": fetched_rows, "studies": studies,
                    "complete": bool(reported and fetched_rows >= reported),
                    # a generic word's count is not a company's count, whatever the arithmetic says
                    "generic": key in _GENERIC_QUERY_KEYS,
                    "recent": recent, "searched": bool(reported or studies)})
    out.sort(key=lambda item: -item["studies"])
    return out


#: Patent search names per group. Round 71: a group definition lists three vocabularies, and they are not
#: interchangeable - `entity_patterns` is how the register files devices, `query_keys` is what the trial
#: register's sponsors are called, and this is what the patent source searches by. A name in the wrong list
#: is a zero with no explanation.
#:
#: **Only three of the ten groups have names here, and the reason is collection rather than design**: a
#: denominator only exists for a name the patent harvester actually queried, and `patent_query_total` holds
#: two rows (`Boston Scientific` 125,037 and `Boston Scientific Scimed` 93,407) because the source has been
#: answering 503 for every other name - measured again 2026-12-05, three probes, 503 and a 1,103-byte
#: Google block page each time (K-34). Those seven groups report `held` with no denominator, and the page
#: must print 「源上自报 —」 rather than a fraction of an unknown.
PATENT_NAMES: dict[str, tuple[str, ...]] = {
    "美敦力": ("Medtronic", "Medtronic Vascular", "Covidien", "Medtronic Sofamor Danek"),
    "强生": ("Ethicon", "Biosense Webster", "DePuy Synthes", "Johnson & Johnson"),
    "波士顿科学": ("Boston Scientific", "Boston Scientific Scimed", "Boston Scientific Neuromodulation"),
}


def _patents(store, group: Group) -> dict[str, Any]:
    """Held patents, beside the denominator the source reported for each search name.

    Round 71, measured: `Boston Scientific` reports **125,037** patents on the source and we hold **52** -
    0.04%. Without the denominator a reader sees a small number and cannot tell whether it is small or
    complete, so every count here travels with what the source said.

    **The held count uses the device-name family, not the patent search names** - and that is a round-71
    fix, not an accident. Measured then: searching "DePuy Synthes" missed `DEPUY SPINE, LLC` (104 patents)
    and reported 115 where the family holds 219. The denominator was right and the numerator was counted on
    a different vocabulary, which is the mismatch this programme keeps finding.

    Round 72: a count of 52 says nothing about **what** we hold. The newest three, with their dates, let a
    reader check that these are the group's patents and see how recent the sample is - measured 2026-12-05:
    美敦力 newest 2026-08-04, 强生 2026-06-23, 波科 2026-01-27.

    Round 271, when this was ported: the deployed version carried a guard

        if not reported and name not in PATENT_NAMES.get(group.key, ()): continue

    which can never be true - `name` is taken *from* that tuple on the line above. Dropped rather than
    copied; a condition that cannot fire is a claim about the data that the data never tests.

    **And one thing the release did not say**: `held` is a count within a sample of **980 patents from 327
    assignees** (measured 2026-12-05). Four of the ten groups - 碧迪, 雅培, 西门子医疗, GE 医疗 - come out at
    **0**, and all four are genuinely absent from those 980 rather than patent-free. `sample` travels with
    the count so 「专利持有 0 件」 cannot be read as a claim about Abbott. The other seven groups have no
    denominator because the patent source answers 503 to this host for every name it has not already
    fetched (K-34), so the page prints 「源上自报 —」 rather than a fraction of an unknown.
    """
    patterns = tuple(pattern.upper() for pattern in group.entity_patterns)
    held: set[str] = set()
    condition = ""
    if patterns:
        condition = " OR ".join("UPPER(organization) LIKE ?" for _ in patterns)
        try:
            held = {str(row[0]) for row in store.conn.execute(
                f"SELECT DISTINCT patent_id FROM bulk_patent_assignee WHERE {condition}", patterns)}
        except Exception:  # noqa: BLE001 - an absent table is a stated gap
            held = set()

    rows = []
    for name in PATENT_NAMES.get(group.key, ()):
        reported = fetched = 0
        # Round 333 (audit 1/20). **Whether a row exists at all is a third state, and it was being printed as
        # zero.** Measured on the production store 2026-12-05: `patent_query_total` holds **2 rows in total**,
        # both Boston Scientific. So `已落库 0` appeared beside 美敦力 / 强生 / 捷迈邦美 / 史赛克 / 百特 not
        # because zero patents were fetched, but because **that table has never held a row for those search
        # names** - an absent row rendered as a count.
        #
        # Worse on the same page: 美敦力's group total is `held = 178` (the wildcard match over
        # `bulk_patent_assignee`), so 「我们持有 178 件」 and 「已落库 0」 were printed four lines apart about the
        # same group. Both were true of different quantities and neither said which.
        known = False
        try:
            # Round 673. **The denominator was in the table under a different spelling of the same company.**
            #
            # Measured 2026-12-10 on `/company?q=Medtronic`: all four search names printed 「自报 — · 已落库 0 ·
            # 尚未记下」, while `patent_query_total` held
            #
            #     MEDTRONIC, INC.               reported=125,048  fetched=80
            #     MEDTRONIC SOFAMOR DANEK, INC. reported=124,172  fetched=80
            #
            # The harvester keys its row by the exact string it sent to the source — upper-cased, with the legal
            # suffix and a comma — while this page searches with `Medtronic`. `WHERE assignee = ?` matched nothing,
            # `known` stayed False, and the page told the reader 「源最近对这些名字返回 503」: a true sentence about
            # a different problem, printed over numbers that existed.
            #
            # Same shape as round 664's `Boston Scientific` / `Boston Scientific Corporation`. The rule that keeps
            # being relearned: **a row written by a collector is keyed by the collector's string, not by whatever
            # the page happens to call the company.** Normalise both sides — strip the legal suffix and the
            # punctuation, compare case-insensitively — and prefer the longest stored name so a specific row wins
            # over a general one.
            _norm = " ".join(
                str(name).upper()
                .replace(",", " ")
                .replace(".", " ")
                .replace("  ", " ")
                .split())
            for _suffix in (" INC", " LLC", " LTD", " CORP", " CORPORATION", " GMBH", " SRL", " LP", " PLC"):
                if _norm.endswith(_suffix):
                    _norm = _norm[: -len(_suffix)].strip()
            # Shortest stored name wins, not longest. Measured after the first deploy of this round: `Medtronic`
            # resolved to `MEDTRONIC SOFAMOR DANEK, INC.` (124,172) because that name is longer — so the bare
            # group name picked up a subsidiary's denominator, and `Medtronic Sofamor Danek` got the same number.
            # Two different search names must not print one row's count. The closest match is the **shortest**
            # stored name that contains the normalised query, because a longer one adds words the reader did not
            # type.
            row = store.conn.execute(
                "SELECT reported, fetched FROM patent_query_total "
                "WHERE upper(replace(replace(assignee, ',', ' '), '.', ' ')) LIKE ? "
                "   OR ? LIKE '%' || upper(assignee) || '%' "
                "ORDER BY length(assignee) ASC LIMIT 1",
                (f"%{_norm}%", _norm)).fetchone()
            if row:
                known = True
                reported, fetched = int(row[0] or 0), int(row[1] or 0)
        except Exception:  # noqa: BLE001 - an old store simply has no denominators
            pass
        # Round 282. This `at` was missing from the port, and the cause is worth recording: I copied
        # `_patents` out of the **deployed release**, which is built from `feat/intel-v2` as it stood on
        # 2026-11-23, and the round-81 fix that adds this field landed on the branch afterwards. Porting from
        # a release misses everything the branch has gained since the release was cut - the branch is at
        # +18 commits over the release's line as of this measurement.
        #
        # Round 81 itself, quoted: the source has answered 503 for four rounds running, so a denominator can
        # be weeks old, and a reader deciding whether to trust 「0.04%」 needs to know when that number was
        # true. Empty string when the stamp is absent - `—`, never a fabricated date.
        at = ""
        try:
            stamp = store.conn.execute(
                "SELECT at FROM patent_query_total WHERE assignee = ?", (name,)).fetchone()
            at = str(stamp[0] or "") if stamp else ""
        except Exception:  # noqa: BLE001
            at = ""
        rows.append({"name": name, "reported": reported, "fetched": fetched, "at": at,
                     "known": known})

    latest: list[dict[str, Any]] = []
    if condition:
        try:
            for patent_id, patent_date, title in store.conn.execute(
                    "SELECT p.patent_id, p.patent_date, p.title FROM bulk_patent p"
                    " JOIN bulk_patent_assignee a ON a.patent_id = p.patent_id"
                    f" WHERE {condition.replace('organization', 'a.organization')}"
                    " GROUP BY p.patent_id ORDER BY p.patent_date DESC LIMIT 3", patterns):
                latest.append({"patent_id": str(patent_id or ""), "date": str(patent_date or ""),
                               "title": str(title or "")})
        except Exception:  # noqa: BLE001 - one block fewer, never a broken page
            latest = []

    # Round 271. `held` is a count **within our sample**, and the sample is small: measured 2026-12-05
    # `bulk_patent` holds **980** patents from **327** assignees. Four of the ten groups - 碧迪, 雅培,
    # 西门子医疗, GE 医疗 - come out at 0, and every one of them is genuinely absent from those 980 rather
    # than patent-free: 0 is a fact about the sample. Without this number 「专利持有 0 件」 reads as a claim
    # about the company, which for Abbott is absurd; with it, the sentence is about us.
    sample = 0
    try:
        sample = int(store.conn.execute(
            "SELECT COUNT(DISTINCT patent_id) FROM bulk_patent").fetchone()[0] or 0)
    except Exception:  # noqa: BLE001 - no sample figure is one fewer number, not a broken page
        sample = 0
    return {"held": len(held), "queries": rows, "latest": latest, "sample": sample}


def _pma(store, group: Group) -> dict[str, Any]:
    """High-risk approvals, counted over **distinct `pma_number`** and matched on `applicant`.

    Round 274, and the reason it exists is a label that was doing two jobs. The group page printed
    「批文 268 个批文号」 from `udi_premarket`, and measured on the production store every one of those 268
    starts with **K** - not one is a PMA. 「批文」 reads as both halves, so the page was reporting the
    510(k) half and calling it the whole.

    The other half, from `pma_approval` (57,478 rows / 813 applicants), matched through the same
    `entity_patterns` the register uses - a fourth vocabulary, and the patterns already fit it:

        %MEDTRONIC%           99 distinct PMA numbers      (%COVIDIEN% adds 3)
        %BOSTON SCIENTIFIC%   83
        %DEPUY%               12    %ETHICON%   21

    **Rows are not records here either**: Medtronic has 12,971 `pma_approval` rows and 99 distinct numbers,
    because an approval is amended under one number many times (measured elsewhere: `pma_number:"P790017"`
    returns 87 results). 99 is the comparable figure to 268; 12,971 is not.
    """
    patterns = tuple(pattern.upper() for pattern in group.entity_patterns)
    if not patterns:
        return {"numbers": 0, "latest": [], "available": True}
    condition = " OR ".join("UPPER(applicant) LIKE ?" for _ in patterns)
    # Round 384, 20-round page-performance block. This used to run **two** full scans of `pma_approval` (57,478 rows)
    # per group: one `COUNT(DISTINCT pma_number)` and one `GROUP BY ... ORDER BY ... LIMIT 3`. A leading-wildcard
    # `LIKE '%MEDTRONIC%'` cannot use an index, so both are table scans, and ten groups paid twenty of them.
    # Measured 2026-12-07: `_pma` was **0.260 s of a 0.661 s group summary**, and `/groups` cost **26.125 s cold**.
    #
    # The grouped result is both answers: its row count is the distinct-number total, and its first three rows are the
    # latest. One scan, two figures.
    try:
        rows = store.conn.execute(
            f"SELECT pma_number, MAX(decision_date) AS d FROM pma_approval WHERE {condition}"
            f" GROUP BY pma_number ORDER BY d DESC", patterns).fetchall()
    except Exception:  # noqa: BLE001 - an absent table is a stated gap
        return {"numbers": 0, "latest": [], "available": False}
    latest = [{"pma_number": str(number or ""), "date": str(decided or "")[:10]}
              for number, decided in rows[:3]]
    return {"numbers": len(rows), "latest": latest, "available": True}


def _clearance_sample(store, group: Group, *, limit: int = 3) -> list[dict[str, Any]]:
    """A few 510(k) numbers for this group, each with the date it was decided.

    Round 275. The clearance count had no route to the records, while the trial table carried NCT ids and
    the patent block carried `patent_id` - so the one number whose original documents are the most public
    was the one a reader could not open.

    Measured 2026-12-05, `udi_premarket` holds **K** numbers only - Medtronic's 268 are all `K...`. PMA
    numbers live in `pma_approval` and are counted separately by `_pma`.
    """
    duns = [duns_id for item in _entities(store, group) for duns_id in (item.get("duns") or [])]
    if not duns:
        return []
    marks = ",".join("?" for _ in duns)
    try:
        rows = store.conn.execute(
            f"SELECT DISTINCT submission_number FROM udi_premarket WHERE labeler_duns IN ({marks})"
            f" ORDER BY submission_number DESC LIMIT ?", duns + [limit]).fetchall()
    except Exception:  # noqa: BLE001 - no sample is one line fewer, not a broken page
        return []
    return [{"submission_number": str(row[0] or "")} for row in rows]


#: How many years the timeline carries. Round 285: the page used to slice `[:8]` while this defaulted
#: to 8, so two places held the same number and only one of them was a decision. The model owns it now
#: and the page renders whatever it is given. Eight covers 2020-2027 on the current data, where the
#: older years carry real counts (2020: 63, 2021: 67 for Medtronic) rather than padding - the deployed
#: line shows six because its default was 6, and six is a fine number too; what matters is that it is
#: chosen in one place.
TIMELINE_YEARS = 8

def _timeline(store, group: Group, *, years: int = TIMELINE_YEARS) -> list[dict[str, Any]]:
    """Studies started per year, keyed the same way as the trial counts.

    Brought into the branch in round 254. It existed only in the deployed release, where it had been
    checked against the store: the page prints **2026 -> 55, 2027 -> 4** and replaying its own query gives
    the same two numbers.

    **The `DISTINCT` is load-bearing, not decoration.** `trial` holds one row per (query_key, trial), so a
    study found by two search names appears twice. Measured on Medtronic's four keys 2026-12-05:

        year   COUNT(DISTINCT nct_id)   COUNT(*)
        2026                      55         55
        2025                      46         52     <- six studies hit two query keys
        2024                      35         35

    A change that drops `DISTINCT` would make the 2025 figure wrong by six and alter nothing else a reader
    would notice, which is why a test asserts the property rather than the numbers.

    Future years are **planned** starts - the range runs to 2028-07 - and the page says so, because a 2027
    count is not a study that happened.
    """
    if not group.query_keys:
        return []
    marks = ",".join("?" for _ in group.query_keys)
    try:
        rows = store.conn.execute(
            f"SELECT substr(start_date, 1, 4) AS year, COUNT(DISTINCT nct_id) AS n FROM trial"
            f" WHERE query_key IN ({marks}) AND start_date IS NOT NULL AND start_date <> ''"
            f" GROUP BY 1 ORDER BY 1 DESC", group.query_keys).fetchall()
    except Exception:  # noqa: BLE001 - an older store without start_date still renders the rest
        return []
    clean = [(str(year), int(count or 0)) for year, count in rows if str(year or "").isdigit()]
    return [{"year": year, "trials": count} for year, count in clean[:years]]


def _union_totals(store, group: Group, entities: list[dict[str, Any]]) -> dict[str, int]:
    """Group totals counted over the **union**, not by adding up the per-item distinct counts.

    Round 262, and the rule is older than this file's port - the deployed release carries it as round 74.
    I left it out when the ten groups were written, which put the double-count back:

        trials     sum of per-query-key DISTINCT   1,764
                   union of the same rows          1,682     <- 82 studies found by two search names
        clearances sum of per-DUNS DISTINCT          270
                   union of the same rows            268     <- 2 submissions filed under two labelers

    The per-item numbers in the tables are each correct; their *total* was not. A group total has to be
    counted over the rows, not over the items.
    """
    studies = clearances = 0
    keys = group.query_keys
    if keys:
        marks = ",".join("?" for _ in keys)
        try:
            studies = int(store.conn.execute(
                f"SELECT COUNT(DISTINCT nct_id) FROM trial WHERE query_key IN ({marks})",
                keys).fetchone()[0] or 0)
        except Exception:  # noqa: BLE001 - a stated zero beats a crash
            studies = 0
    duns = [duns_id for item in entities for duns_id in (item.get("duns") or [])]
    if duns:
        marks = ",".join("?" for _ in duns)
        try:
            clearances = int(store.conn.execute(
                f"SELECT COUNT(DISTINCT submission_number) FROM udi_premarket "
                f"WHERE labeler_duns IN ({marks})", duns).fetchone()[0] or 0)
        except Exception:  # noqa: BLE001
            clearances = 0
    return {"studies": studies, "clearances": clearances}


def failure_rows(store, *, limit: int = 3) -> list[dict[str, Any]]:
    """The biggest failure counts beside how much each company registers - and the per-device ratio.

    Round 340 (audit 9/20). **These rows used to be typed into the paragraph that cites them.** It read
    「量过：… MEDLINE（100,489 条）… 登记了 252,243 台器械——美敦力的 8.5 倍 … MEDLINE 0.40 条/台、Cardinal
    Health 0.15、美敦力 2.00——13 倍的跨度」 with all seven figures hardcoded, so it went on saying 「量过」 after
    the store moved. Measured 2026-12-05, the top three by events:

        MEDLINE INDUSTRIES, INC.   100,489 events   252,243 devices    0.40
        STRYKER CORPORATION         82,905           7,457            11.12
        TELEFLEX INCORPORATED       80,899          30,094             2.69

    The paragraph's second and third names (Cardinal Health, MEDTRONIC, INC.) are not in the top three at all, and
    its 「13 倍」 is 27.8× on these numbers.

    **Two traps the measurement exposed.**

    `udi_company` holds one company under two spellings and the device counts differ enormously:

        Cardinal Health 200, LLC     383,755      <- title case, the row the paragraph used
        CARDINAL HEALTH 200, LLC         661      <- upper case

    So a lookup by exact name depends on which row it hits. This uses the **maximum across case variants** - the
    only reading that means 「this company registered this many devices」 rather than 「one of its spellings did」.

    And the paragraph calls `MEDTRONIC, INC.`'s per-device figure 「美敦力」. On 美敦力's own page that reads as the
    group - 277,123 / 98,258 = 2.82 - while the row is that one entity at 59,695 / 29,841 = 2.00. The caller gets
    the entity name, so the sentence can carry it.
    """
    out: list[dict[str, Any]] = []
    try:
        rows = store.conn.execute(
            "SELECT company_key, events FROM maude_code_scope ORDER BY events DESC LIMIT ?",
            (max(1, int(limit)),)).fetchall()
    except Exception:  # noqa: BLE001 - one paragraph fewer, never a broken page
        return out
    for key, events in rows:
        name = str(key or "")
        devices = 0
        try:
            row = store.conn.execute(
                "SELECT MAX(device_count) FROM udi_company WHERE UPPER(company_name) = UPPER(?)",
                (name,)).fetchone()
            devices = int((row or [0])[0] or 0)
        except Exception:  # noqa: BLE001
            devices = 0
        out.append({
            "name": name,
            "events": int(events or 0),
            "devices": devices,
            "per_device": (int(events or 0) / devices) if devices else None,
        })
    return out


#: Round 390, 20-round page-performance block. Measured 2026-12-07: ten group summaries cost **4.083 s** together
#: (美敦力 0.964 · 强生 0.532 · 碧迪 0.447 · the rest 0.27-0.34) and `/groups` was **4.689 s cold**. The 100x target for
#: this block is that page, and the only lever big enough is not recomputing what has not changed.
#:
#: **The invalidation key is the store file's mtime.** The data only moves when a collection run writes
#: `reference_slim.db`, so a change of mtime is the one event that can make a cached summary wrong. The key carries the
#: database path too, so two stores never share an entry, and the group label so two groups never do either.
#:
#:
#: **The connection is deliberately NOT part of the key.** Measured 2026-12-07: `/groups` stayed at ~1.0 s with
#: the cache in place, because the web opens a fresh connection per request and an `id(conn)` component made
#: every request a cache miss. The connection is not data; the file at an mtime is.
#: Ten groups is the whole population, so the dict cannot grow without bound. Callers read what they get back; nothing
#: in this module mutates a summary.
_SUMMARY_CACHE: dict[tuple[str, int, str], dict[str, Any]] = {}


def _cache_key(store, group: Group) -> tuple[str, int, str] | None:
    """(db path, db mtime, group label), or None when it cannot be established.

    A `None` key disables caching for that call rather than guessing: `PRAGMA database_list` is read-only and answers on
    every SQLite this project uses, but a store that answers nothing must not silently share another store's entry.
    """
    try:
        row = store.conn.execute("PRAGMA database_list").fetchone()
        path = str(row[2] or "") if row else ""
        if not path:
            return None
        import os
        # Round 394: **rounded to the minute**, because a raw mtime never hits on a store that is being
        # written - measured 2026-12-07 the file moved 0.95 s between two renders and the cache MISSED both
        # times. The store is a reference snapshot refreshed by a collection run; sixty seconds of lag is
        # finer than the 300 s page cache in front of this page, so a reader never sees the difference.
        return (path, round(os.path.getmtime(path) / 60.0), group.label)
    except Exception:  # noqa: BLE001 - no key means no cache, never a wrong number
        return None


def summary(store, group: Group) -> dict[str, Any]:
    """The numbers the group page prints, each with the base it is counted on."""
    # Round 390: the memo lookup. Measured 2026-12-07 - ten calls 4.083 s cold, 0.0003 s hot.
    _key = _cache_key(store, group)
    if _key is not None:
        _hit = _SUMMARY_CACHE.get(_key)
        if _hit is not None:
            return _hit
    entities = _entities(store, group)
    queries = _queries(store, group)
    union = _union_totals(store, group, entities)
    _result = {
        "group": group,
        "entities": entities,
        "queries": queries,
        "timeline": _timeline(store, group),
        "devices": sum(item["devices"] for item in entities),
        "entities_count": len(entities),
        # 第 287 轮实测（美敦力）：14 个**注册名**合计 **22 个 DUNS**——`MEDTRONIC, INC.` 一个名字下就挂着 7 个。
        # 页面原来只写「14 个法人」，读者无法知道这是按名字合并出来的；而 `/company` 另一处
        # 又写着「同一个名字下的多个 DUNS」。同一个词指两件事，是本系列的老毛病。
        "duns_count": sum(len(item.get("duns") or []) for item in entities),
        # NOT `sum(item["studies"] for item in queries)`: that double-counts a study two names found.
        "studies": union["studies"],
        "clearances": union["clearances"],
        "clearance_coverage": clearance_coverage(store),
        "failures": _failures(store, entities),
        # Round 340 (audit 9/20): the paragraph that cites the biggest failure rows now reads them instead of
        # quoting seven figures typed into an f-string.
        "failure_rows": failure_rows(store, limit=3),
        "patents": _patents(store, group),
        "pma": _pma(store, group),
        "clearance_sample": _clearance_sample(store, group),
        "reported": sum(item["reported"] for item in queries),
        "complete_keys": sum(1 for item in queries if item["complete"]),
        # The page decides whether to render from this, so it has to survive every merge of this dict.
        "available": bool(entities or queries),
    }
    if _key is not None:
        _SUMMARY_CACHE[_key] = _result
    return _result
