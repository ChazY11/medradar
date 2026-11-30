"""The keyword buckets behind "which direction is being developed", in one place.

Round 35. The list first lived inline in `pages.py`, and the round-34 measurement script kept its own copy - so the two
drifted immediately: the script dropped `ct `, measured 222 unclassified, while the page said 184. Two copies of one rule
is the defect this project keeps fixing, so the rule now has exactly one home and both the page and the audit tool import
it.

What this is and is not: `interventions` is free text, so matching is keyword-based, word-boundary anchored, and **not** an
official product code. A trial can hit several buckets, and some rows name no device at all - which is why `summary()`
reports the residual rather than only the hits.
"""

from __future__ import annotations

import re
import sqlite3
from typing import Any, Iterable

BUCKETS: dict[str, tuple[str, ...]] = {
    "膝关节": ("knee",),
    "髋关节": ("hip",),
    "脊柱": ("spine", "spinal", "lumbar", "cervical"),
    "肩/肘": ("shoulder", "glenoid", "elbow", "humerus", "acromion"),
    "足踝": ("ankle", "foot", "hallux"),
    "齿科": ("dental", "tooth", "periodontal", "denture", "implantology"),
    "机器人/导航": ("robot", "robotic", "navigation", "rosa", "mpact"),
    "影像": ("imaging", "mri", "ct ", "ultrasound", "indocyanine"),
    "心血管": ("cardiac", "vascular", "stent", "catheter", "pacemaker", "valve", "cabg", "coronary"),
    "创伤/骨折": ("fracture", "trauma", "screw", "plate", "locking", "nail", "plating", "osteotomy"),
    "创面/敷料": ("wound", "dressing", "graft", "suture", "closure"),
    "关节部件": ("femoral", "femur", "stem", "bearing", "liner", "cement", "tray", "patella",
                 "acetabular", "cementless", "cemented", "metal"),
    # Round 35 additions, each from a word that actually appeared in the residual: bone graft and matrices are their own
    # family; neurostimulation is neither an implant nor a drug; and a whole set of rows name an operation rather than a
    # device (laparotomy, hysterectomy, resective), which belongs in its own row rather than inflating "unknown".
    "生物材料/骨移植": ("grafting", "matrix", "bone", "allograft", "biologic", "cartilage", "chondral"),
    "神经调控": ("stimulation", "nerve", "tdcs", "vagus", "neuromodulation"),
    "术式（非器械）": ("laparotomy", "hysterectomy", "laparoscopic", "resective", "resection",
                       "education", "emergency", "elective"),
    "非器械（药物/疗法）": ("ivonescimab", "pembrolizumab", "placebo", "dose", "intravenous",
                           "injection", "therapy", "agent", "asciminib"),
}

#: Words that carry no direction at all. Kept here so the residual report does not list "patient" or "study" as if they
#: were a missing category.
NOISE = frozenset(
    "the a an of and or to in with for on by vs at is are be as from using use study system device implant cohort arm "
    "group trial treatment procedure surgery surgical non single double blind open evaluation clinical comparison "
    "compared safety efficacy intervention standard conventional material care approach data patients patient goal "
    "control health field digital dual mobility proximal repair study device".split()
)


def matches(text: str, words: Iterable[str]) -> bool:
    """Word-boundary matching, with a trailing space marking a deliberate prefix form (e.g. `ct `).

    Substring matching was wrong here in a way that mattered: `"stem" in "system"` is true, so every device called
    "… System" was counted as a joint component (measured 2026-11-30).
    """
    for word in words:
        if word.endswith(" "):
            if word in text:
                return True
        elif re.search(rf"\b{re.escape(word)}s?\b", text):
            return True
    return False


def buckets_for(text: str) -> list[str]:
    body = (text or "").lower()
    return [label for label, words in BUCKETS.items() if matches(body, words)]


def residual_words(texts: Iterable[str], *, limit: int = 10) -> list[tuple[str, int]]:
    """The most frequent meaningful words among rows no bucket claims - the next round's evidence."""
    counts: dict[str, int] = {}
    for text in texts:
        body = (text or "").lower()
        if buckets_for(body):
            continue
        for token in re.findall(r"[a-z][a-z\-]{3,}", body):
            token = token.strip("-")
            if token in NOISE or len(token) < 4:
                continue
            counts[token] = counts.get(token, 0) + 1
    return sorted(counts.items(), key=lambda item: -item[1])[:limit]


def _default_since_year() -> int:
    """Rows started in the last two years, by the machine's clock - stated on the page rather than assumed."""
    import time

    return time.gmtime().tm_year - 2


def _year_of(value: str) -> int:
    head = (value or "")[:4]
    return int(head) if head.isdigit() else 0


def summary(connection: sqlite3.Connection, *, active_only: bool = True,
            recent_since_year: int | None = None) -> dict[str, Any]:
    """Counts per bucket, the residual, and how much of it could ever be classified.

    `naming_nothing` is the honest ceiling: rows whose interventions text carries no device or procedure noun at all
    (empty, or only generic words). Adding keywords cannot reach those, so the page can state the bound instead of
    promising that the residual will keep shrinking.
    """
    where = (" WHERE status IN ('RECRUITING','ACTIVE_NOT_RECRUITING')" if active_only else "")
    rows = [(row[0], str(row[1] or ""), str(row[2] or "")) for row in connection.execute(
        f"SELECT LOWER(COALESCE(interventions,'')), start_date, lead_sponsor FROM trial{where}")]
    counts: dict[str, int] = {label: 0 for label in BUCKETS}
    # Round 36: "the hottest direction" is a claim about now, so each bucket also carries how much of it started
    # recently. The cut-off is a year, stated on the page, not a silent default: rows with no start date are excluded
    # from the share and counted separately, because a share over an unknown denominator is a made-up number.
    since = int(recent_since_year) if recent_since_year else _default_since_year()
    recent: dict[str, int] = {label: 0 for label in BUCKETS}
    dated_hits: dict[str, int] = {label: 0 for label in BUCKETS}
    dated = 0
    residual: list[str] = []
    # Who is doing it, per direction. Sponsor strings are used exactly as the registry wrote them: the same group can
    # appear under several names, so this is "who filed these", not "how many companies".
    sponsors: dict[str, dict[str, int]] = {label: {} for label in BUCKETS}
    for text, start, sponsor in rows:
        hit = buckets_for(text)
        year = _year_of(start)
        if year:
            dated += 1
        for label in hit:
            counts[label] += 1
            if year:
                dated_hits[label] += 1
                if year >= since:
                    recent[label] += 1
            if sponsor:
                sponsors[label][sponsor] = sponsors[label].get(sponsor, 0) + 1
        if not hit:
            residual.append(text)
    naming_nothing = 0
    for text in residual:
        tokens = [t for t in re.findall(r"[a-z][a-z\-]{3,}", text) if t not in NOISE and len(t) >= 4]
        if not tokens:
            naming_nothing += 1
    # Denominator is the bucket's **dated** rows, not its total: an undated row cannot be said to have started recently
    # or not, and dividing by the total would report a share the dates do not support.
    shares = {label: (round(recent[label] / dated_hits[label] * 100, 0) if dated_hits[label] else None)
              for label in BUCKETS if counts[label]}
    return {
        "active": len(rows),
        "counts": {label: value for label, value in sorted(counts.items(), key=lambda item: -item[1]) if value},
        "recent_share": {label: shares[label] for label in sorted(shares, key=lambda name: -(counts[name]))},
        "top_sponsors": {
            label: sorted(sponsors[label].items(), key=lambda item: (-item[1], item[0]))[:2]
            for label in BUCKETS if counts[label] and sponsors[label]},
        "recent_since_year": since,
        "dated": dated,
        "residual": len(residual),
        "residual_share": round(len(residual) / len(rows) * 100, 0) if rows else 0.0,
        "naming_nothing": naming_nothing,
        "residual_words": residual_words(residual),
    }
