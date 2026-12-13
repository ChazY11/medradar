"""What each 510(k) says its predecessor was, and where it says it.

Why this exists
---------------
`/device` has always printed one of two sentences about lineage:

    血缘：这份批文没有声称前代，也没有别的批文声称它是前代。

and there was **no table behind that sentence** — `data_inventory.py` listed a `k510_lineage` artifact as
"夜间重建", but `reference_slim.db` never had the table. So the page asserted a negative it had not checked:
it is the same defect as round 43's patent date and round 96's 「没有适应症字段」, a claim about absence made
without a query.

What it stores
--------------
One row per (subject, claimed predicate)::

    subject_k       the clearance whose text claims it
    predicate_k     the K number the text names
    section_name    which section the name was found in (predicate_device / predicate_comparison)
    evidence        the sentence containing the name, trimmed — so a reader can check the extraction
    extracted_at    when we read it

Deliberately absent: `char_start` / `char_end`. Round 719 measured that `split_sections()` does not record
offsets and that its sections cover 57 % of `K263827` — 84 % of `K100037`. Summing section lengths would
place a reader at the wrong character in the PDF, so this table stores the sentence instead of a position.
The sentence is checkable; a wrong offset is not.

Deliberately excluded: a predicate number equal to the subject's own. Measured on the corpus, 447 K numbers
were extracted from 229 documents, and a share of them were the subject quoting its own clearance date
(「cleared in K130027」 inside K102996's own section is different; 「The following table presents a
comparison」 naming K242952 inside K242952 is self-reference).
"""

from __future__ import annotations

import re
import sqlite3
from typing import Any, Iterable, Mapping

SCHEMA = """
CREATE TABLE IF NOT EXISTS k510_lineage (
    subject_k       TEXT NOT NULL,
    predicate_k     TEXT NOT NULL,
    section_name    TEXT NOT NULL,
    evidence        TEXT,
    extracted_at    TEXT NOT NULL,
    source          TEXT NOT NULL DEFAULT 'corpus510k',
    relation_type   TEXT NOT NULL DEFAULT 'regulatory_predicate',
    PRIMARY KEY (subject_k, predicate_k)
);
CREATE INDEX IF NOT EXISTS k510_lineage_predicate ON k510_lineage(predicate_k);

-- Round 720. **Absence of an edge cannot distinguish "we read it and it claimed nothing" from
-- "we never read it".** Without this table the page has to guess, and guessing in the direction of
-- 「没有声称前代」 is the exact defect this lane exists to fix.
CREATE TABLE IF NOT EXISTS k510_lineage_scan (
    subject_k           TEXT PRIMARY KEY,
    predicate_sections  INTEGER NOT NULL,
    edges               INTEGER NOT NULL,
    scanned_at          TEXT NOT NULL
);
"""

#: `K` followed by exactly six digits, not embedded in a longer token.
_K_NUMBER = re.compile(r"(?<![A-Z0-9])K(\d{6})(?![0-9])")

#: Sections whose text can name a predecessor. `predicate_comparison` is the table form; `predicate_device`
#: is the prose form. Both are already produced by `documents.split_sections`.
PREDICATE_SECTIONS = ("predicate_device", "predicate_comparison")

#: 第 322 轮（#574 的第二个案例）。`K251702` 的 `K231671` 就在我们语料里，但落在
#: `substantial_equivalence`（「…legally marketed predicate devices ( K231671 )」）与
#: `applicant_identity`（PDF 的「1.3 Predicate Device」表格被并进了这一节）——
#: 两个都不在上面的名单里，于是页面说「没有可用的前代编号」。
#:
#: 这两节**不能无条件扫**：它们会提到别的号码（同批次的兄弟申请、早期版本）。
#: 所以只在**句子本身带有前代线索**时才收（见 `CUE`），并且照样存下那句原文——
#: 读者能核，我们也不必放宽到"这一节里的每个 K 号都算前代"。
CUE_SECTIONS = ("substantial_equivalence", "applicant_identity")

#: 判定"这句在谈前代"的线索词。窄是有意的：`predicate`、`substantial equivalence(ly)`、
#: `legally marketed`、`compared (to|with)`。实测 `K251702` 两处都命中第一、二条。
CUE = re.compile(r"predicate|substantial(?:ly)?\s+equivalent|legally\s+marketed|compared\s+(?:to|with)",
                 re.I)


def has_predicate_cue(text: str) -> bool:
    """这段文字里有没有"在谈前代"的线索词。"""
    return bool(CUE.search(str(text or "")))


REGULATORY_PREDICATE = "regulatory_predicate"
EXTERNAL_MEASUREMENT_PREDICATE = "external_measurement_predicate"
INDEXED_ASSOCIATION = "indexed_association"

#: Relation types describe the scope of the regulatory comparison, not a technical family tree.
#: A competitor can be a valid predicate; an external measurement module can be one too. Neither is
#: automatically the subject product's technical predecessor.
_APPLICANT_STOPWORDS = {
    "inc", "llc", "ltd", "limited", "corporation", "company", "gmbh", "medical",
    "system", "systems", "systeme", "medizin", "healthcare", "health", "technologies",
    "technology", "device", "devices", "group", "holdings", "usa",
}
_COMPANY_CUE = re.compile(
    r"\b(?:incorporated|inc|llc|ltd|limited|corporation|gmbh|lifesciences)\b", re.I)
_MEASUREMENT_CUE = re.compile(
    r"external|accessor|compatib|interoperab|measurement|monitor|module", re.I)


def document_applicant(document: Mapping[str, Any]) -> str:
    """The filer's own name, without swallowing a later predicate table into the answer."""
    for key in ("applicant", "applicant_name", "submitter"):
        value = str(document.get(key) or "").strip()
        if value:
            return value[:240]
    sections = document.get("sections") or {}
    identity = str(sections.get("applicant_identity") or "")
    return next((line.strip() for line in identity.splitlines() if line.strip()), "")[:240]


def _applicant_tokens(value: str) -> set[str]:
    return {
        token for token in re.findall(r"[a-z]{4,}", str(value or "").lower())
        if token not in _APPLICANT_STOPWORDS
    }


def _relation_type(body: str, match: re.Match[str], subject_applicant: str) -> str:
    """Separate a same-manufacturer predicate from an external measurement comparison.

    The predicate table prints the K number before the company. We therefore inspect the following
    row fragment, not a whole section (which would smear the first manufacturer over every row).
    Unknown applicant means unknown scope: retain the generic regulatory relation rather than guess.
    """
    applicant_tokens = _applicant_tokens(subject_applicant)
    if not applicant_tokens:
        return REGULATORY_PREDICATE
    following = body[match.end():match.end() + 220]
    following_tokens = _applicant_tokens(following)
    if applicant_tokens.intersection(following_tokens):
        return REGULATORY_PREDICATE
    if _COMPANY_CUE.search(following) and _MEASUREMENT_CUE.search(body):
        return EXTERNAL_MEASUREMENT_PREDICATE
    return REGULATORY_PREDICATE


def extract(text: str, subject_k: str, section_name: str, *, cue_only: bool = False,
            subject_applicant: str = "") -> list[dict[str, str]]:
    """Every K number in `text` that is not the subject itself, with the sentence it appeared in.

    The sentence is kept because it is the only thing a reader can check: we have no offsets (see the module
    docstring), so a bare number would be an unfalsifiable claim.
    """
    subject = str(subject_k or "").strip().upper()
    found: dict[str, dict[str, str]] = {}
    body = str(text or "")
    for match in _K_NUMBER.finditer(body):
        predicate = f"K{match.group(1)}"
        if predicate == subject or predicate in found:
            continue
        start = max(0, body.rfind(".", 0, match.start()) + 1)
        end = body.find(".", match.end())
        sentence = body[start:end + 1 if end >= 0 else len(body)]
        sentence = re.sub(r"\s+", " ", sentence).strip()[:300]
        if cue_only:
            # 表格行没有句号：`K231671` 所在的那一段是「 Company Device Name Product Code K231671 …」，
            # 线索「1.3 Predicate Device」在**上一行**。所以线索允许往前看 240 字符——
            # 但只看这一小段，不是整节，否则就把「这一节里所有号码」又放回来了。
            window = body[max(0, match.start() - 240):match.end() + 60]
            if not (has_predicate_cue(sentence) or has_predicate_cue(window)):
                continue
        # Round 720. **Evidence that does not contain the claim is not evidence.**
        #
        # Measured on the first build: `K242952` recorded predicate `K933125` with the sentence
        # 「The following table presents a comparison of the similarities and differences between…」 —
        # a table preamble. The number sat in an unpunctuated table cell, so `rfind(".")` walked back
        # past it into the paragraph above. A reader following that sentence finds no `K933125` in it,
        # which makes the row uncheckable and therefore worse than absent.
        #
        # The window is only used when the sentence boundary fails; when it does fire, the number is
        # guaranteed inside the stored text.
        if predicate not in sentence:
            window_start = max(0, match.start() - 120)
            window_end = min(len(body), match.end() + 180)
            sentence = re.sub(r"\s+", " ", body[window_start:window_end]).strip()[:300]
        found[predicate] = {"subject_k": subject, "predicate_k": predicate,
                            "section_name": section_name, "evidence": sentence,
                            "relation_type": _relation_type(body, match, subject_applicant)}
    return list(found.values())


def connect(path: str) -> sqlite3.Connection:
    connection = sqlite3.connect(path, timeout=60)
    connection.row_factory = sqlite3.Row
    connection.executescript(SCHEMA)
    # Round 720b. **CREATE TABLE IF NOT EXISTS cannot add a column to a table that already exists.**
    # The production table was created by round 704 without a `source` column, so folding the nightly pass
    # failed with "table k510_lineage has no column named source" on the real database while passing every
    # test on a freshly created one. Migrate in place rather than asking a human to drop a table.
    columns = {str(row[1]) for row in connection.execute("PRAGMA table_info(k510_lineage)")}
    if "source" not in columns:
        connection.execute(
            "ALTER TABLE k510_lineage ADD COLUMN source TEXT NOT NULL DEFAULT 'corpus510k'")
    if "relation_type" not in columns:
        connection.execute(
            "ALTER TABLE k510_lineage ADD COLUMN relation_type TEXT NOT NULL "
            "DEFAULT 'regulatory_predicate'")
        # Existing index-only rows must not inherit the document-claim default. Their source is
        # the openFDA index, not a sentence in the archived filing. Run only during this one-time
        # migration, never on an ordinary read-only page connection.
        connection.execute(
            "UPDATE k510_lineage SET relation_type = ? WHERE source = 'nightly_json'",
            (INDEXED_ASSOCIATION,),
        )
    connection.commit()
    return connection


def replace_subject(connection: sqlite3.Connection, subject_k: str,
                    rows: Iterable[Mapping[str, Any]], *, extracted_at: str) -> int:
    """Replace one subject's rows wholesale, so a re-run cannot leave a stale edge behind."""
    subject = str(subject_k).strip().upper()
    with connection:
        connection.execute("DELETE FROM k510_lineage WHERE subject_k = ?", (subject,))
        count = 0
        for row in rows:
            connection.execute(
                "INSERT OR REPLACE INTO k510_lineage(subject_k, predicate_k, section_name, evidence,"
                " extracted_at, relation_type) VALUES(?,?,?,?,?,?)",
                (subject, str(row["predicate_k"]), str(row["section_name"]),
                 row.get("evidence"), extracted_at,
                 str(row.get("relation_type") or REGULATORY_PREDICATE)))
            count += 1
    return count


def record_scan(connection: sqlite3.Connection, subject_k: str, *, predicate_sections: int,
                edges: int, scanned_at: str) -> None:
    """Remember that this subject was looked at, whatever the result was."""
    connection.execute(
        "INSERT INTO k510_lineage_scan(subject_k, predicate_sections, edges, scanned_at)"
        " VALUES(?,?,?,?) ON CONFLICT(subject_k) DO UPDATE SET"
        " predicate_sections=excluded.predicate_sections, edges=excluded.edges,"
        " scanned_at=excluded.scanned_at",
        (str(subject_k).strip().upper(), int(predicate_sections), int(edges), scanned_at))


def scanned(connection: sqlite3.Connection, subject_k: str) -> dict[str, Any] | None:
    """Did we read this subject's text, and how many predicate sections did it have?"""
    try:
        row = connection.execute(
            "SELECT predicate_sections, edges, scanned_at FROM k510_lineage_scan WHERE subject_k = ?",
            (str(subject_k).strip().upper(),)).fetchone()
    except sqlite3.OperationalError:
        return None
    return dict(row) if row else None


def import_json(connection: sqlite3.Connection, data: Mapping[str, Any], *,
                extracted_at: str) -> dict[str, int]:
    """Fold `k510_lineage.json` into the table without overwriting a row that carries evidence."""
    edges = (data or {}).get("edges") or {}
    inserted = skipped = 0
    with connection:
        for subject, items in edges.items():
            key = str(subject).strip().upper()
            for item in items or []:
                parent = str((item or {}).get("parent") or "").strip().upper()
                if not parent or parent == key:
                    continue
                cursor = connection.execute(
                    "INSERT OR IGNORE INTO k510_lineage(subject_k, predicate_k, section_name,"
                    " evidence, extracted_at, source, relation_type) VALUES(?,?,?,?,?,?,?)",
                    (key, parent, "nightly", None, extracted_at, "nightly_json", INDEXED_ASSOCIATION))
                if cursor.rowcount:
                    inserted += 1
                else:
                    skipped += 1
    return {"inserted": inserted, "already_present": skipped}


def by_source(connection: sqlite3.Connection) -> dict[str, int]:
    """Edges per source. Never quote one source's edge count as the total."""
    try:
        rows = connection.execute(
            "SELECT source, COUNT(*) n FROM k510_lineage GROUP BY 1 ORDER BY 2 DESC").fetchall()
    except sqlite3.OperationalError:
        return {}
    return {str(row[0]): int(row[1]) for row in rows}


def predecessors(connection: sqlite3.Connection, subject_k: str) -> list[dict[str, Any]]:
    """What this clearance claims as its predecessor."""
    try:
        rows = connection.execute(
            "SELECT predicate_k, section_name, evidence, source, relation_type "
            "FROM k510_lineage WHERE subject_k = ?"
            " ORDER BY (source = 'corpus510k') DESC, predicate_k",
            (str(subject_k).strip().upper(),)).fetchall()
    except sqlite3.OperationalError:
        return []
    return [dict(row) for row in rows]


def successors(connection: sqlite3.Connection, predicate_k: str) -> list[dict[str, Any]]:
    """Which later clearances claim this one as their predecessor."""
    try:
        rows = connection.execute(
            "SELECT subject_k, section_name, evidence, source, relation_type "
            "FROM k510_lineage WHERE predicate_k = ?"
            " ORDER BY (source = 'corpus510k') DESC, subject_k",
            (str(predicate_k).strip().upper(),)).fetchall()
    except sqlite3.OperationalError:
        return []
    return [dict(row) for row in rows]


def generation_diff(old_by_quantity: Mapping[str, list], new_by_quantity: Mapping[str, list]
                    ) -> dict[str, list[dict[str, str]]]:
    """Align two generations by 量 and say what changed. Pure: takes two `by_quantity` mappings.

    Measured 2026-12-10 before writing this: of 4,000 lineage edges, only **256 have both documents on disk**
    and 46 of those yield parameters on both sides. So this function runs on a small set — and the honest
    reason for the smallness is document coverage, not the diff.

    A 量 present on one side only is `new` or `gone`, **not** `changed` — a parameter the predecessor never
    stated is not a parameter that moved. Values are compared as `value unit` strings: `8 Fr` and `8.0 Fr` are
    reported as different, because normalising them here would claim a precision the documents do not show.
    """
    out: dict[str, list[dict[str, str]]] = {"changed": [], "new": [], "gone": []}
    for quantity in sorted(set(old_by_quantity) | set(new_by_quantity)):
        old = {f"{i.get('value')} {i.get('unit')}".strip() for i in (old_by_quantity.get(quantity) or [])}
        new = {f"{i.get('value')} {i.get('unit')}".strip() for i in (new_by_quantity.get(quantity) or [])}
        if quantity not in (old_by_quantity or {}):
            out["new"].extend({"quantity": quantity, "value": v} for v in sorted(new))
            continue
        if quantity not in (new_by_quantity or {}):
            out["gone"].extend({"quantity": quantity, "value": v} for v in sorted(old))
            continue
        # Round 731. **Reporting the same 量 three times contradicts itself.** The first version put
        # `length 8 Fr → 9 Fr` under `changed` *and* `9 Fr` under `new` *and* `8 Fr` under `gone` — a reader
        # would see one change described as an addition, a removal and a change at once. A 量 present on both
        # sides with no shared value is **one** entry: the change.
        if old and new and not (old & new):
            out["changed"].append({"quantity": quantity,
                                   "value": f"{'、'.join(sorted(old))} → {'、'.join(sorted(new))}"})
            continue
        out["new"].extend({"quantity": quantity, "value": v} for v in sorted(new - old))
        out["gone"].extend({"quantity": quantity, "value": v} for v in sorted(old - new))
    return out


def coverage(connection: sqlite3.Connection) -> dict[str, Any]:
    """How much of the corpus this table actually describes — never report edges without this."""
    try:
        row = connection.execute(
            "SELECT COUNT(*) AS edges, COUNT(DISTINCT subject_k) AS subjects,"
            " COUNT(DISTINCT predicate_k) AS predicates FROM k510_lineage").fetchone()
    except sqlite3.OperationalError:
        return {"edges": 0, "subjects": 0, "predicates": 0}
    return {"edges": int(row["edges"]), "subjects": int(row["subjects"]),
            "predicates": int(row["predicates"])}
