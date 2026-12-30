"""Sentence-level extraction of deals from filing narrative.

This is deliberately **not** a company-specific matcher. It knows the grammar English filings use to report a transaction and nothing about Boston
Scientific, Scivita or TingSN; the acceptance case works because the grammar is general, not because those names appear in a list.

Two forms carry almost every disclosed deal in a 10-Q/10-K/8-K:

    On September 11, 2026, we entered into a definitive agreement to acquire 100 percent of Jiangsu TingSN Technology Co.
    On August 24, 2026, we completed our acquisition of 100 percent of Scivita Medical Technology Co.

Both name the date, the state (signed vs completed) and the ownership share — which is exactly the difference the directive demands between 「已签署
协议」 and 「已完成收购」. Where a filing reports a third party's deal ("X acquired Y"), the pattern still fires, but the acquirer comes from the text
rather than from the filer, and confidence drops because we did not see the parties' own filing.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Iterable

from .schema import Entity, Event, Evidence, status_from_phrase

_MONTHS = (
    "January|February|March|April|May|June|July|August|September|October|November|December"
)

#: "On <Month D, YYYY>," opens a deal sentence in these filings. It is **required**: making it optional was measured (round 111) and raised the
#: hits on one 10-Q from 8 to 18 while the document states 7 acquisitions - the extra ten were narrative re-statements and risk-factor mentions.
#: Recall is worth chasing later with a better precision story; an undated sentence is now left alone rather than dated with today.
_DATE = rf"(?:On\s+)?(?P<date>(?:{_MONTHS})\s+\d{{1,2}},\s+\d{{4}})"

#: Filer as acquirer, agreement form. The share is optional because some filings state it elsewhere.
_FILER_SIGNED = re.compile(
    rf"{_DATE}[, ]*(?:we|the Company|our company)\s+"
    r"(?:entered into|announced our entry into|signed|executed)\s+"
    r"(?:a|an|the)\s+(?:definitive\s+)?(?:agreement|merger agreement)\s+"
    r"(?:to acquire|to purchase|for the acquisition of)\s+"
    r"(?:(?P<pct>\d{1,3})\s*(?:percent|%)\s+of\s+)?"
    r"(?P<target>[A-Z\u4e00-\u9fff][^.,;()]{2,90})",
    re.IGNORECASE,
)

#: Filer as acquirer, completed form.
_FILER_COMPLETED = re.compile(
    rf"{_DATE}[, ]*(?:we|the Company|our company)\s+(?:completed|closed|consummated)\s+"
    r"(?:our\s+|the\s+)?(?:acquisition|purchase)\s+of\s+"
    r"(?:(?P<pct>\d{1,3})\s*(?:percent|%)\s+of\s+)?"
    r"(?P<target>[A-Z\u4e00-\u9fff][^.,;()]{2,90})",
    re.IGNORECASE,
)

#: First-person completed form: "..., we acquired 100% of the outstanding shares of X."
#: The third-party matcher expects a longer proper-name-shaped subject and misses the two-letter
#: subject "we" at this boundary. Keep this separate filer path to the measured grammar, not every
#: occurrence of "acquired": an explicit On/effective date is still required and the accounting
#: guards below still run. Production SEC examples: Beijing GKE Science & Technology Co and AffloVest.
_FILER_ACQUIRED = re.compile(
    rf"\b(?:On|effective)\s+(?P<date>(?:{_MONTHS})\s+\d{{1,2}},\s+\d{{4}})[, ]*we\s+acquired\s+"
    r"(?:(?P<pct>\d{1,3})\s*(?:percent|%)\s+of\s+)?"
    r"(?P<target>[A-Z\u4e00-\u9fff][^.,;()]{2,90})",
    re.IGNORECASE,
)

#: First-person completed form with the transaction date *after* the object:
#: "We acquired 100% of the outstanding shares of GKE GmbH and SAL GmbH on October 16, 2023".
#: Measured production SEC paragraph also states a second acquisition ("effective December 31,
#: 2023, we acquired ... Beijing GKE"). The leading-date path above recovers only the second one.
#: Require an explicit filer subject and trailing on/effective date; accounting/asset/parcel guards
#: still run on the cleaned target. Audit prose such as "which was acquired by the Company on ..."
#: has a passive auxiliary and is not matched.
_FILER_ACQUIRED_TRAILING_DATE = re.compile(
    r"\b(?:we|the Company|our company)\s+acquired\s+"
    r"(?:(?P<pct>\d{1,3})\s*(?:percent|%)\s+of\s+)?"
    r"(?P<target>[A-Z\u4e00-\u9fff][^.,;()]{2,140}?)\s+(?:on|effective)\s+"
    rf"(?P<date>(?:{_MONTHS})\s+\d{{1,2}},\s+\d{{4}})\b",
    re.IGNORECASE,
)

#: Completed asset-rights purchase with an explicit seller phrase:
#: "On July 3, 2024, the Company acquired from <seller> (alias) th e global rights to RM2, ..."
#: The seller may have a parenthetical alias and source OCR may split "the" as "th e". Never make the
#: seller the target: capture only the explicit rights-to-asset phrase after it. Measured on exact production
#: SEC rows: only the two Lantheus RM2 summaries match; ordinary acquired-from sentences stay on the reject path.
_FILER_ACQUIRED_FROM_RIGHTS = re.compile(
    rf"{_DATE}[, ]*(?:we|the Company|our company)\s+acquired\s+from\s+"
    r"(?P<seller>[A-Z][A-Za-z0-9&.'\- ]{1,80}?)"
    r"(?:\s*\([^)]{0,100}\))?"
    r"\s+(?:(?:th\s+e|the)\s+)?"
    r"(?P<target>(?:(?:all|the|certain|exclusive|global|worldwide|intellectual|property)\s+)*"
    r"rights?\s+to\s+[^,.;()]{2,90})",
    re.IGNORECASE,
)

#: Third party as acquirer: "X acquired Y" / "X acquired 100 percent of Y". Fires for competitor deals reported in someone else's filing.
_THIRD_PARTY = re.compile(
    rf"{_DATE}[, ]*(?P<acquirer>[A-Z][\w&.,'\- ]{{2,60}}?)\s+"
    r"(?:acquired|completed the acquisition of)\s+"
    r"(?:(?P<pct>\d{1,3})\s*(?:percent|%)\s+of\s+)?"
    r"(?P<target>[A-Z\u4e00-\u9fff][^.,;()]{2,90})",
    re.IGNORECASE,
)

#: Words that end a company name in running text and must not be swallowed by the target group.
_STOP = re.compile(r"\s+(?:for|in|from|to|with|and|on|at|of)\s+", re.IGNORECASE)


#: 申报正文里指代申报人自己的说法。它们不是第三方。
_FILER_WORDS = {"the company", "we", "our company", "the registrant", "company", "us"}

#: 叙述句的特征词：出现这些词说明抓到的是句子片段，不是公司名。
_PROSE_WORDS = re.compile(
    r"\b(?:reflects|reflect|primarily|including|includes|in the|of the|related to|as part of|amount|amounts|"
    r"securities|shares|million|billion|net|total|approximately|excluding|amortization|amortized|"
    r"depreciation|respectively|activities|step-up|assumed|obligations|goodwill|intangible|inventory)\b",
    re.IGNORECASE)

#: Accounting line items and dangling references are not acquisition targets.  Measured on
#: production SEC acquisitions 2026-12-30: phrases such as "an intangible asset", "contracts",
#: "IPR&D", "and liabilities assumed is not yet finalized" and "by the Company" became company
#: names.  Keep this narrow: real targets beginning with Technology/Contracts followed by a
#: proper name, and real asset purchases such as "certain assets related ..." must still pass.
_ACCOUNTING_TARGET = re.compile(
    r"^(?:(?:and|or)\s+)?(?:(?:an?|the|certain|such|these|those|all|any|two|three|four|\d+)\s+)?"
    r"(?:intangible\s+assets?|tangible\s+assets?|intellectual\s+property(?:\s+assets?)?|"
    r"ipr&d|in-process\s+research(?:\s+and\s+development)?|goodwill|inventory|liabilities)\b",
    re.IGNORECASE,
)
_GENERIC_TARGETS = frozenset({
    "technology", "contracts", "contract", "by the company", "the company",
    "company", "asset", "assets", "the asset", "the assets", "an asset", "certain assets",
    "assets related", "assets related to", "assets associated", "assets associated with",
    "the assets related", "the assets related to", "the assets associated", "the assets associated with",
    "certain assets related", "certain assets related to", "certain assets associated", "certain assets associated with",
})
# "acquired from Life Molecular Imaging ..." names the seller in a prepositional
# phrase; without the asset/rights it is not an acquisition target.  Likewise
# "by the Company" is a passive-voice actor fragment.  Reject only a leading whole
# preposition.  Raw evidence and the original match remain untouched.
_PREPOSITIONAL_TARGET = re.compile(r"^(?:from|by|of|to|for|with|at|in|on)\s+", re.IGNORECASE)
# Narrative heading that leaked into the third-party acquirer capture:
# "Year ended March 31, 2024 Acquisition We acquired ...".  A heading-led pronoun
# is not a company name; skipping it is safer than emitting the period-end as date.
_NARRATIVE_LEAD = re.compile(r"^(?:acquisitions?|purchases?|mergers?|dispositions?)\b", re.IGNORECASE)
# Real-estate parcels are not medical-industry M&A signals.  Measured production
# 2026-12-30: TransMedics' "acquired two parcels adjacent to the Premises ... from
# the Landlord" became "TransMedics 收购 two parcels adjacent".  Require a counted
# land unit so a company such as "Parcel Genomics Inc." is never touched.
_REAL_ESTATE_TARGET = re.compile(
    r"^(?:approximately\s+|about\s+|adjacent\s+)?"
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+(?:\.\d+)?)\s+"
    r"(?:parcels?|acres?|hectares?|tracts?)\b",
    re.IGNORECASE,
)
# "We acquired FDA clearance / CE Mark approval ... on DATE" is a regulatory
# milestone, not an acquisition.  This only rejects a target that starts with a
# clearance/approval noun (optionally after a regulator/mark prefix); companies
# whose names merely contain such words are untouched.
_REGULATORY_CLEARANCE_TARGET = re.compile(
    r"^(?:(?:fda|ce|pma|510\s*\(?k\)?)\s+)?(?:clearance|approval|authori[sz]ation|certification)\b",
    re.IGNORECASE,
)


def _is_non_entity_target(value: str) -> bool:
    text = re.sub(r"\s+", " ", str(value or "")).strip(" ,.;:")
    return (text.casefold() in _GENERIC_TARGETS
            or bool(_ACCOUNTING_TARGET.search(text))
            or bool(_PREPOSITIONAL_TARGET.search(text))
            or bool(_REGULATORY_CLEARANCE_TARGET.search(text))
            or bool(_REAL_ESTATE_TARGET.search(text)))


def _norm_for_filer(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower().rstrip(".,;:"))


def _looks_like_prose(value: str) -> bool:
    """第三方收购方候选是否其实是句子片段：过长、含抽象词、或不像专名。"""
    text = str(value or "").strip()
    if not text or len(text) > 60:
        return True
    # A lowercase sentence connector is not a company name. Pure filer phrases
    # ("we", "the company", "our company", "the registrant") are converted to
    # the filer before this guard.  A lowercase fragment that merely contains
    # "we" (e.g. "and effective December 31, 2023, we") is still prose, not a
    # third-party acquirer; allowing it duplicated the second deal in a
    # two-date paragraph with the first deal's date.
    if text[0].islower():
        return True
    if _PROSE_WORDS.search(text) or _NARRATIVE_LEAD.search(text):
        return True
    # 公司名一般不超过 6 个词
    return len(text.split()) > 6


def _clean_target(raw: str) -> str:
    """Trim trailing clauses a regex cannot tell apart from the name."""
    text = re.sub(r"\s+", " ", raw).strip(" ,.;:()")
    # A right/licence grant names the asset or product line being acquired,
    # not the generic words "all rights".  Keep the object after "to" and stop
    # at ordinary scope/explanatory connectors (for/in/of/...) or a trailing
    # legal hedge.  Measured production example: Zomedica acquired all rights
    # to the TRUFORMA product line for both human and animal applications.
    rights = re.match(
        r"^(?:(?:all|the|certain|exclusive|global|worldwide|intellectual|property)\s+)*rights?\s+to\s+(.+)$",
        text, re.IGNORECASE)
    if rights:
        asset = rights.group(1)
        # Only explicit scope/use clauses are trailing metadata.  Do not split
        # on ordinary of/in/for words inside a named product or platform.
        asset = re.split(
            r"\s+for\s+(?:both\b|use\b|human\b|animal\b|clinical\b|diagnostic\b|research\b|"
            r"commercial\b|internal\b|educational\b|domestic\b)", asset, maxsplit=1, flags=re.IGNORECASE)[0]
        asset = re.split(
            r"\s+for\s+(?:(?:approximately|about|around|up\s+to|at\s+least|consideration|cash|total|of)\s+)*\$",
            asset, maxsplit=1, flags=re.IGNORECASE)[0]
        asset = re.split(r"\s+(?:pursuant|as part of|subject to|which|that)\b", asset, maxsplit=1)[0]
        asset = re.sub(r"^the\s+", "", asset.strip(" ,.;:"), flags=re.IGNORECASE)
        if len(asset) >= 3:
            return asset
    # An asset purchase can name a concrete product line after "the/certain assets of".
    # Keep the named asset (not the accounting noun "assets").  Only the prepositional "assets of ..."
    # form is rewritten here; "certain assets related to ..." remains on the ordinary path below.
    assets = re.match(
        r"^(?:(?:all|the|certain|selected|specified)\s+)?assets\s+of\s+(.+)$",
        text, re.IGNORECASE)
    if assets:
        asset = re.split(r"\s+(?:pursuant|as part of|subject to|which|that)\b", assets.group(1), maxsplit=1)[0]
        asset = re.split(
            r"\s+for\s+(?:(?:approximately|about|around|up\s+to|at\s+least|consideration|cash|total|of)\s+)*\$",
            asset, maxsplit=1, flags=re.IGNORECASE)[0]
        asset = re.sub(r"^the\s+", "", asset.strip(" ,.;:"), flags=re.IGNORECASE)
        if len(asset) >= 3:
            return asset
    # Asset purchases often describe the acquired technology/product line as
    # "certain assets related to <name> from <seller>" or "certain assets associated with <portfolio>".
    # Recover that named subject, not the accounting fragment "certain assets related".  A literal
    # 91-character capture that ends in a one-letter token was cut mid-word by the target regex; drop
    # only that dangling fragment (measured: "... portfolio o").
    named_assets = re.match(
        r"^(?:(?:all|the|certain|selected|specified)\s+)?assets\s+"
        r"(?:related\s+to|associated\s+with)\s+(.+)$",
        text, re.IGNORECASE)
    if named_assets:
        asset = named_assets.group(1)
        asset = re.split(r"\s+from\s+(?=[A-Z])", asset, maxsplit=1, flags=re.IGNORECASE)[0]
        asset = re.split(r"\s+(?:pursuant|as part of|subject to|which|that)\b", asset, maxsplit=1)[0]
        asset = re.split(
            r"\s+for\s+(?:(?:approximately|about|around|up\s+to|at\s+least|consideration|cash|total|of)\s+)*\$",
            asset, maxsplit=1, flags=re.IGNORECASE)[0]
        asset = re.sub(r"^the\s+", "", asset.strip(" ,.;:"), flags=re.IGNORECASE)
        if len(str(raw).strip()) >= 90:
            asset = re.sub(r"\s+[A-Za-z]$", "", asset).strip(" ,.;:")
        if len(asset) >= 3 and asset.casefold() not in _GENERIC_TARGETS:
            return asset
    # 「acquisition of the remaining shares of Bolt Medical」抽到的目标是 "the remaining shares"——那是个短语，不是公司。
    # 见到这种股份描述就取 of 之后的真实实体名；整句语义（买下剩余股份）仍记在 extra 里。
    # 股份/权益短语：`the remaining shares of X`、`all outstanding shares of X`、`the remaining 50 % interest of X`、
    # `the stock of X`。抽出来的是短语不是公司名，所以取 of/in 之后的实体；取不出来就把整条丢掉（返回空），
    # 而不是把 "the stock" 当成一家公司——那是把噪声写进情报库。
    # Measured production SEC acquisitions 2026-12-30: issued share capital and
    # noncontrolling/its remaining interests are also ownership descriptions,
    # not target names.  Keep the entity after of/in and trim only explicit
    # trailing legal prose or a cash amount, never ordinary words such as
    # "of" / "for" inside a company name.  Cash amounts may carry a disclosure
    # qualifier ("for approximately $ 2", "for cash consideration of $ ..."):
    # trim only when the clause actually ends in a literal dollar amount.
    interest_prefix = (
        r"(?:all\s+(?:of\s+(?:the\s+|its\s+)?)?)?(?:the\s+|its\s+)?(?:entire\s+)?"
        r"(?:remaining\s+|outstanding\s+)*(?:noncontrolling\s+)?(?:[\d.]+\s*%\s+)?"
    )
    interest_kind = (
        r"(?:shares|stake|stock|equity interests?|(?:membership|ownership)\s+interests?|"
        r"(?:issued\s+)?share\s+capital|interest|equity)"
    )
    shares = re.match(interest_prefix + interest_kind + r"\s+(?:of|in)\s+(.+)$", text, re.IGNORECASE)
    if shares:
        name = shares.group(1).strip(" ,.;:")
        name = re.split(r"\s+(?:pursuant|as part of|subject to|which|that)\b", name, maxsplit=1)[0]
        name = re.split(
            r"\s+for\s+(?:(?:approximately|about|around|up\s+to|at\s+least|consideration|cash|total|of)\s+)*\$",
            name, maxsplit=1, flags=re.IGNORECASE)[0]
        return name.strip(" ,.;:")
    if re.match(r"^" + interest_prefix + interest_kind + r"$", text, re.IGNORECASE):
        return ""
    head = _STOP.split(text, maxsplit=1)[0]
    # A trailing hedge ("pursuant to", "as part of") never belongs to a company name.
    head = re.split(r"\s+(?:pursuant|as part of|subject to|which|that)\b", head, maxsplit=1)[0]
    return head.strip(" ,.;:")


def _iso(date_text: str) -> tuple[str | None, str]:
    for fmt in ("%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(date_text.replace(",", ", ").replace("  ", " ").strip(), fmt).date().isoformat(), "day"
        except ValueError:
            continue
    return None, "unknown"


def _paragraphs(text: str) -> list[str]:
    """Split on blank lines and sentence ends, so a quote can point at a re-findable place."""
    return [chunk.strip() for chunk in re.split(r"\n{2,}|(?<=\.)\s{2,}", text) if chunk.strip()]


def extract_acquisitions(
    text: str,
    *,
    acquirer_name: str,
    source_url: str,
    source_type: str = "sec_10q",
    published_at: str | None = None,
    technology_tags: Iterable[str] = (),
    regions: Iterable[str] = (),
) -> list[Event]:
    """Every acquisition the document states, as events. No company knowledge required.

    `acquirer_name` is the filer (whoever filed the document); it is the party the word "we" refers to, which is why the two filer patterns can name
    an acquirer without repeating it.
    """
    events: list[Event] = []
    for index, paragraph in enumerate(_paragraphs(text)):
        # Within one paragraph the specific filer patterns run before the
        # third-party fallback.  A sentence such as "the Company completed the
        # acquisition of X" matches both: the filer rule emits "完成收购", then
        # the fallback normalizes "the Company" back to the filer and emits a
        # second, generic "收购" object with the same event_id.  Keep the first
        # (more specific) event for this paragraph.  Cross-paragraph repeats
        # deliberately remain separate candidates so schema.dedupe() can merge
        # their evidence without losing the second quotation here.
        emitted_in_paragraph: set[str] = set()
        for pattern, kind in (
            (_FILER_SIGNED, "signed"),
            (_FILER_COMPLETED, "completed"),
            (_FILER_ACQUIRED_TRAILING_DATE, "filer"),
            (_FILER_ACQUIRED, "filer"),
            (_FILER_ACQUIRED_FROM_RIGHTS, "filer"),
            (_THIRD_PARTY, "third"),
        ):
            for match in pattern.finditer(paragraph):
                target = _clean_target(match.group("target"))
                if len(target) < 3 or _is_non_entity_target(target):
                    continue  # 只剩 "the stock" / 会计科目这类假目标时不报
                # `phrase` 必须在使用之前定义：round 112 把它留在下面，导致 third 分支引用未定义变量，
                # 美敦力整家公司的扫描直接崩掉（UnboundLocalError）。
                phrase = match.group(0)
                date_text = match.group("date") if "date" in match.groupdict() else ""
                event_date, precision = _iso(date_text) if date_text else (None, "unknown")
                pct = match.groupdict().get("pct")
                raw_acquirer = str(match.group("acquirer") or "") if kind == "third" else ""
                acquirer = acquirer_name if kind != "third" else _clean_target(raw_acquirer)
                if kind == "third":
                    # A subordinate clause can precede the real actor:
                    # "On February 12, 2021, pursuant to which Longview acquired Butterfly Network"
                    # and "... compared to the same period in 2025. We acquired the product".
                    # Recover that explicit subject before the generic prose guard; never invent one.
                    if (re.match(r"^(?:compared|versus|relative)\b", raw_acquirer.strip(), re.IGNORECASE)
                            and re.search(r"(?:^|[.,]\s*)(?:we|the company|our company|the registrant)\s*$",
                                          raw_acquirer.strip(" ,"), re.IGNORECASE)
                            and not re.search(
                                r"\bin\s+connection\s+with\s+(?:our|the\s+company['’]s?)\s+(?:prior\s+)?acquisition\b",
                                str(match.group("target") or ""), re.IGNORECASE)):
                        kind = "filer"
                        acquirer = acquirer_name
                        status = status_from_phrase(phrase)
                    elif re.match(r"^(?:pursuant|according)\b", acquirer, re.IGNORECASE):
                        resolved = re.split(r"\b(?:which|whom)\s+", raw_acquirer, maxsplit=1, flags=re.IGNORECASE)
                        candidate = _clean_target(resolved[1]) if len(resolved) == 2 else ""
                        if candidate and not _looks_like_prose(candidate):
                            acquirer = candidate
                    # 实测（round 112，强生/BD 的申报）："the Company acquired X" 是申报人自己，不是第三方；
                    # 而 "primarily reflects non-marketable securities acquired in the Exact Sciences acquisition" 这种叙述句
                    # 会被当成一家叫 "primarily reflects non-marketable securities" 的公司。两条都得挡。
                    if kind == "third" and _norm_for_filer(acquirer) in _FILER_WORDS:
                        kind = "filer"
                        acquirer = acquirer_name
                        status = status_from_phrase(phrase)
                    elif kind == "third" and _looks_like_prose(acquirer):
                        continue

                status = status_from_phrase(phrase)
                if status == "unknown":
                    status = "signed" if kind == "signed" else ("completed" if kind == "completed" else "unknown")

                # Confidence counts what the sentence itself proves, not how big the deal is.
                confidence = 0.55
                if precision == "day":
                    confidence += 0.15
                if pct and int(pct) >= 100:
                    confidence += 0.10
                if source_type in ("sec_10q", "sec_10k", "sec_8k"):
                    confidence += 0.10
                if kind == "third":
                    confidence -= 0.20
                confidence = round(min(0.95, max(0.05, confidence)), 2)

                # Importance is about the world, not about our certainty: full ownership of a named company is a structural move.
                importance = 0.45
                if pct and int(pct) >= 100:
                    importance += 0.20
                if status == "completed":
                    importance += 0.10
                importance = round(min(0.95, importance), 2)

                title_state = {"signed": "签署协议收购", "completed": "完成收购", "third": "收购", "filer": "收购"}.get(kind, "收购")
                share = f"{pct}% " if pct else ""
                candidate = Event(
                    event_type="acquisition",
                    title=f"{acquirer} {title_state} {share}{target}",
                    summary=_sentence(paragraph, match.start(), match.end()),
                    entities=[
                        Entity(name=acquirer, role="acquirer", raw=acquirer),
                        Entity(name=target, role="target", raw=match.group("target").strip()),
                    ],
                    evidence=[
                        Evidence(
                            url=source_url,
                            source_type=source_type,
                            published_at=published_at,
                            quote=_sentence(paragraph, match.start(), match.end()),
                            location=f"paragraph {index + 1}",
                        )
                    ],
                    event_date=event_date,
                    event_date_precision=precision,
                    source_published_at=published_at,
                    status=status,
                    technology_tags=list(technology_tags),
                    regions=list(regions),
                    confidence=confidence,
                    importance=importance,
                    extra={
                        "ownership_percent": int(pct) if pct else None,
                        "stake_purchase": bool(re.search(r"remaining shares|remaining stake", phrase, re.IGNORECASE)),
                        "matched_pattern": pattern.pattern[:60],
                    },
                )
                if candidate.event_id in emitted_in_paragraph:
                    continue
                emitted_in_paragraph.add(candidate.event_id)
                events.append(candidate)
    return events


#: 重大协议的对手方。8-K `item 1.01` 的正文几乎总以「entered into a … agreement with X」交代对方是谁，
#: 但标题里只有申报人自己——round 123 实测：18 条 licensing 事件，**没有一条**有对手方。授权/合作情报的价值就在对方是谁。
_COUNTERPARTY = re.compile(
    # 备选顺序必须"长在前"：`(?:a|an|the)` 会先把 "an underwriting" 的 "a" 吃掉，留下 "n underwriting"。
    r"(?:entered into|entering into|concluded|signed)\s+(?:an|a|the)?\s*"
    # 真实文本常把协议简称塞在中间：`underwriting agreement (the "EUR Underwriting Agreement") with Barclays Bank PLC`。
    r"(?P<kind>[\w\s\-]{2,40}?)\s*(?:agreement|arrangement|contract)\s*(?:\([^)]{0,90}\))?\s*"
    r"(?:with|among|between)\s+"
    r"(?P<party>[A-Z\u4e00-\u9fff][\w&.,'\- \u4e00-\u9fff]{2,70})",
    re.IGNORECASE,
)

#: 修剪对手方名后面的目的状语与修饰语：`X for the sale of products`、`Y to develop catheters`、
#: `Bank of America, N.A., as administrative agent` 里的 `as …` 都不是名字的一部分。
_PARTY_TAIL = re.compile(
    # 逗号前不一定有空格（"Barclays Bank PLC, Citigroup …"），所以逗号单独处理；
    # 目的/修饰语（for / to / as / pursuant …）则要求前置空白，避免切坏 "N.A." 这类缩写。
    r",\s+.*$|\s+(?:and|for|to|as|pursuant|whereby|which|in order)\s+.*$", re.IGNORECASE)


def extract_counterparty(text: str) -> tuple[str, str] | None:
    """从 8-K 正文里取（协议类型, 对手方）。取不到返回 None——不猜。"""
    for match in _COUNTERPARTY.finditer(text or ""):
        party = _PARTY_TAIL.sub("", match.group("party")).strip(" ,.;:")
        kind = re.sub(r"\s+", " ", match.group("kind")).strip().lower()
        if len(party) < 3 or party.lower().startswith(("the ", "us ", "its ")):
            continue
        return party, kind
    return None


def _sentence(paragraph: str, start: int, end: int) -> str:
    """The sentence around a match, so a quote can be pasted back into the source and found."""
    left = paragraph.rfind(". ", 0, start)
    right = paragraph.find(". ", end)
    begin = 0 if left < 0 else left + 2
    finish = len(paragraph) if right < 0 else right + 1
    return re.sub(r"\s+", " ", paragraph[begin:finish]).strip()
