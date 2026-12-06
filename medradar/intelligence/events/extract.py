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
    r"(?P<target>[A-Z][^.,;()]{2,90})",
    re.IGNORECASE,
)

#: Filer as acquirer, completed form.
_FILER_COMPLETED = re.compile(
    rf"{_DATE}[, ]*(?:we|the Company|our company)\s+(?:completed|closed|consummated)\s+"
    r"(?:our\s+|the\s+)?(?:acquisition|purchase)\s+of\s+"
    r"(?:(?P<pct>\d{1,3})\s*(?:percent|%)\s+of\s+)?"
    r"(?P<target>[A-Z][^.,;()]{2,90})",
    re.IGNORECASE,
)

#: Third party as acquirer: "X acquired Y" / "X acquired 100 percent of Y". Fires for competitor deals reported in someone else's filing.
_THIRD_PARTY = re.compile(
    rf"{_DATE}[, ]*(?P<acquirer>[A-Z][\w&.,'\- ]{{2,60}}?)\s+"
    r"(?:acquired|completed the acquisition of)\s+"
    r"(?:(?P<pct>\d{1,3})\s*(?:percent|%)\s+of\s+)?"
    r"(?P<target>[A-Z][^.,;()]{2,90})",
    re.IGNORECASE,
)

#: Words that end a company name in running text and must not be swallowed by the target group.
_STOP = re.compile(r"\s+(?:for|in|from|to|with|and|on|at|of)\s+", re.IGNORECASE)


def _clean_target(raw: str) -> str:
    """Trim trailing clauses a regex cannot tell apart from the name."""
    text = re.sub(r"\s+", " ", raw).strip(" ,.;:()")
    # 「acquisition of the remaining shares of Bolt Medical」抽到的目标是 "the remaining shares"——那是个短语，不是公司。
    # 见到这种股份描述就取 of 之后的真实实体名；整句语义（买下剩余股份）仍记在 extra 里。
    shares = re.match(r"(?:the\s+)?(?:remaining\s+)?(?:shares|stake|equity interest|interest)\s+(?:of|in)\s+(.+)$", text, re.IGNORECASE)
    if shares:
        text = shares.group(1).strip()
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
        for pattern, kind in ((_FILER_SIGNED, "signed"), (_FILER_COMPLETED, "completed"), (_THIRD_PARTY, "third")):
            for match in pattern.finditer(paragraph):
                target = _clean_target(match.group("target"))
                if len(target) < 3:
                    continue
                date_text = match.group("date") if "date" in match.groupdict() else ""
                event_date, precision = _iso(date_text) if date_text else (None, "unknown")
                pct = match.groupdict().get("pct")
                acquirer = acquirer_name if kind != "third" else _clean_target(match.group("acquirer"))
                if kind == "third" and not acquirer:
                    continue

                phrase = match.group(0)
                status = status_from_phrase(phrase) if kind != "third" else status_from_phrase(phrase)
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

                title_state = {"signed": "签署协议收购", "completed": "完成收购", "third": "收购"}.get(kind, "收购")
                share = f"{pct}% " if pct else ""
                events.append(
                    Event(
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
                )
    return events


def _sentence(paragraph: str, start: int, end: int) -> str:
    """The sentence around a match, so a quote can be pasted back into the source and found."""
    left = paragraph.rfind(". ", 0, start)
    right = paragraph.find(". ", end)
    begin = 0 if left < 0 else left + 2
    finish = len(paragraph) if right < 0 else right + 1
    return re.sub(r"\s+", " ", paragraph[begin:finish]).strip()
