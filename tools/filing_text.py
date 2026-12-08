"""Read an SEC filing's **text**, not its XBRL numbers.

Round 459. `docs/DATA_STRATEGY.md` names this as the main cause of the platform's founding failure:

    层                   判定
    SEC 已接入但只读 XBRL数字   主因：`sec_financials.py` 只有 12 个数字标签，没有任何申报正文

and the evidence it points at is a pair of deals that were 「在 10-Q 正文里写得清清楚楚，系统一条都没有」.

Measured 2026-12-08 against Boston Scientific's 10-Q for the quarter ended 2026-09-30
(`.../000088572526000070/bsx-20260930.htm`): **2,193,705 bytes, 222,265 characters of text**, containing
`Scivita` 8 times and `TingSN` 5 times. The sentences around them carry more than the `/intel` page does:

    Scivita  「completed our acquisition of 100 percent of Scivita Medical」
             「upfront cash payment of $213 million」
             「up to $30 million upon achievement of a commercialization milestone」
    TingSN   「entered into a definitive agreement to acquire 100 percent of Jiangsu TingSN」
             「approximately $250 million and up to an additional $75 million」
             「expected to close during the fourth quarter of 2026」

That is the difference between 「波科在中国买了两家」 and a fact a development director can act on: how much, paid
how, closing when, and whether it has already closed.

**What this module does not do**, deliberately: it does not decide importance, does not summarise, and does not
guess. It returns sentences with their positions so a human - or the model, which is told to quote the source - can
check. Everything it cannot find it reports as missing, never as zero.

Founder rule 4 lives in `classify_stage`: 已完成交割 / 已签约未交割 / 仅公告 are read from the filing's own verbs
(`completed our acquisition` versus `entered into a definitive agreement`), never inferred from the headline.
"""

from __future__ import annotations

import html
import re
import urllib.request
from dataclasses import dataclass, field
from typing import Iterable

#: Sentences longer than this are cut at the boundary rather than returned whole; a 10-Q paragraph can run 900 chars.
MAX_SENTENCE = 700

#: Round 460b. Full stops that end an abbreviation, not a sentence.
_ABBREVIATIONS = frozenset((
    "Inc", "Ltd", "Co", "Corp", "LLC", "L.L.C", "U.S", "U.K", "No", "Mr", "Ms", "Dr", "St",
    "Jan", "Feb", "Mar", "Apr", "Jun", "Jul", "Aug", "Sep", "Sept", "Oct", "Nov", "Dec",
    "approx", "est", "vs", "e.g", "i.e",
))

_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")

_UA = "MedRadar research contact@medradar.icu"

_COMPLETED = ("completed our acquisition", "we completed the acquisition", "completed the acquisition",
              "consummated")
_SIGNED = ("entered into a definitive agreement", "entered into an agreement", "definitive agreement to acquire",
           "signed a definitive agreement")


@dataclass
class Mention:
    """One company name found in a filing, with the sentences around it."""

    name: str
    count: int
    sentences: list[str] = field(default_factory=list)

    @property
    def amounts(self) -> list[str]:
        """Dollar figures in the sentences around this mention, as written."""
        found: list[str] = []
        for sentence in self.sentences:
            for match in re.finditer(r"\$\s?[\d,.]+\s*(?:million|billion)?", sentence):
                value = re.sub(r"\s+", " ", match.group(0)).strip()
                if value not in found:
                    found.append(value)
        return found


#: Round 527. **A page's furniture is not the article.**
#:
#: Measured 2026-12-09 on the live brief: one row's 「原文读数」 printed
#:
#:     $62 FDA M&A Recalls Earnings Cybersecurity AI Cardiac Diabetes Diagnostics
#:     window.siteName = 'MedTech Dive'; An article
#:
#: — a nav menu and an inline script, presented as the source's figures. `text_of` stripped tags but kept whatever sat
#: inside `<script>`, `<style>`, `<nav>`, `<header>`, `<footer>` and `<aside>`, so `_body_figures` found a `$` in the
#: chrome and quoted it. Removing those elements first is the fix; the regexes are non-greedy and case-insensitive
#: because the outlet's markup is not ours to assume.
_DROP_ELEMENTS = re.compile(
    r"<(script|style|noscript|svg|nav|header|footer|aside|form)\b[^>]*>.*?</\1\s*>",
    re.I | re.S)


def text_of(raw: str) -> str:
    """The filing's readable text. Tags out, entities decoded, whitespace collapsed."""
    cleaned = _DROP_ELEMENTS.sub(" ", raw or "")
    # An unclosed or self-closing script leaves its body behind; drop to end-of-input in that case rather than keep it.
    cleaned = re.sub(r"<(script|style)\b[^>]*>.*$", " ", cleaned, flags=re.I | re.S)
    without_tags = re.sub(r"<[^>]+>", " ", cleaned)
    decoded = html.unescape(without_tags)
    return re.sub(r"\s+", " ", decoded).strip()


def fetch(url: str, *, timeout: float = 90.0) -> str:
    """The filing's bytes as text. SEC requires a user agent that identifies the caller."""
    request = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept": "text/html"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


_ITEM = re.compile(r"Item\s+(\d+\.\d{2})\s+([A-Z][^.]{0,120})\.?\s")


def items_of_8k(text: str, *, limit: int = 6) -> list[tuple[str, str, str]]:
    """An 8-K's Item headings and the first sentence after each: ``(number, heading, first_sentence)``.

    Round 460. The brief's filing lane reads EDGAR's *index*, so today's rows read
    「Microbot Medical Inc. 提交 8-K（重大事项）」 and the page folds them into a paragraph admitting
    「SEC 的提要里没有正文，所以这些条目没有可判断的内容」. Measured 2026-12-08, the body of exactly that filing
    (`.../000149315226055704/form8-k.htm`, 46,363 bytes, 9,192 characters) says:

        Item 1.01 Entry Into a Material Definitive Agreement
        「On December 1, 2026, Microbot Medical Inc. … entered into an At Market Issuance Sales Agreement …
         having an aggregate offering price of up to $30,000,000」

    So 「我们读不到」 was true of the index and false of the filing. This function is the difference: the Item number,
    its standard heading, and the filing's own first sentence - nothing that is not in the document.
    """
    out: list[tuple[str, str, str]] = []
    for match in _ITEM.finditer(text):
        number = match.group(1)
        heading = re.sub(r"\s+", " ", match.group(2)).strip(" .")
        after = split_sentences(text[match.end():match.end() + 700])
        if not after:
            continue
        # Round 460c. **An abbreviation at the end of a "sentence" means the split was wrong, not the sentence short.**
        # 「Inc.」「Ltd.」「Co.」 can close a sentence or sit inside one, and no rule distinguishes them from the text
        # alone - so the repair belongs here, at the consumer: keep taking the next sentence while the one we have
        # ends in an abbreviation. Measured on the real 8-K, Item 1.01 came back as 「…Microbot Medical Inc.」 and
        # said nothing; joined, it carries the agreement and the $30,000,000.
        sentence = after[0]
        for following in after[1:4]:
            # Round 462c. **Measure the token, not its punctuation.** `rsplit(" ")[-1].rstrip(".,")` on
            # 「(“B.」 gave `(“B` - three characters, so the join stopped one fragment early and the sentence still
            # ended before the amount. Letters and digits only.
            tail = re.sub(r"[^A-Za-z0-9]", "", sentence.rsplit(" ", 1)[-1])
            if (tail not in _ABBREVIATIONS and len(tail) > 2) or len(sentence) > 400:
                break
            sentence = (sentence + " " + following).strip()
        if sentence and (number, heading, sentence) not in out:
            out.append((number, heading, sentence))
        if len(out) >= limit:
            break
    return out


def operations_of_8k(text: str, *, limit: int = 6) -> list[str]:
    """Short factual readings of an 8-K body: the standard Item readings, in one place.

    Only the Items whose meaning is defined by the form itself. Anything else returns nothing rather than a guess -
    an Item 8.01 「Other Events」 can be about anything, and paraphrasing it here would be inventing.
    """
    readings: list[str] = []
    for number, heading, sentence in items_of_8k(text, limit=limit):
        if number == "1.01":
            readings.append(f"重大协议（Item 1.01）：{sentence}")
        elif number == "2.02":
            readings.append(f"业绩公告（Item 2.02）：{sentence}")
        elif number == "2.03":
            readings.append(f"新增债务义务（Item 2.03）：{sentence}")
        elif number == "5.02":
            readings.append(f"高管变动（Item 5.02）：{sentence}")
        elif number == "8.01":
            readings.append(f"其他事项（Item 8.01）：{sentence}")
        elif number == "1.02":
            readings.append(f"终止重大协议（Item 1.02）：{sentence}")
    return readings


def split_sentences(text: str) -> list[str]:
    """Sentences, split on a full stop followed by a capital - with abbreviations left alone.

    Round 460b. A naive split cuts 「Scivita Medical Technology Co., Ltd.」 in half, which is worse than not splitting
    at all: measured on a real 8-K, Item 1.01's first sentence came back as 「On December 1, 2026, Microbot Medical
    Inc.」 and said nothing. `Inc.`, `Ltd.`, `Co.`, `Corp.`, `U.S.`, `No.` and a bare initial all end with a period and
    are followed by a capital in ordinary filing prose.
    """
    parts: list[str] = []
    start = 0
    for match in _SPLIT.finditer(text):
        head = text[start:match.start()]
        tail = head.rsplit(" ", 1)[-1].rstrip(".")
        # Round 460d. **No single-letter exemption.** The first version skipped a split when the word before the full
        # stop was one capital letter, intending to protect 「J. Smith」 - and then 「We did A. Then we did B.」 came
        # back as one sentence, measured by its own test. Initials are rare in filing prose; a one-letter sentence end
        # is not, and the list above already covers every abbreviation that actually occurs.
        if tail in _ABBREVIATIONS:
            continue
        parts.append(head.strip())
        start = match.start()
    parts.append(text[start:].strip())
    return [part for part in parts if part]


def sentences_around(text: str, keyword: str, *, others: Iterable[str] = (), limit: int = 6) -> list[str]:
    """The sentences that belong to `keyword`, and no others.

    Round 459b. **A symmetric character window reads the neighbour's verb.** Measured on a synthetic two-company
    paragraph built from the real 10-Q wording: `+/- 320` characters around `Jiangsu TingSN` reached back into
    「we completed our acquisition of Scivita Medical」, so TingSN - which the filing says is *signed, closing in Q4* -
    was classified **已完成交割**, and Scivita's `$213 million` and `$30 million` appeared in TingSN's amounts.

    So: find the sentence containing the mention, then take following sentences only until one names a different
    company. Amounts usually sit one sentence after the name (「The purchase price consists of an upfront cash
    payment of approximately $250 million」), so stopping at the name alone would lose them; stopping at a character
    count loses the boundary.
    """
    others_upper = [other for other in others if other and other != keyword]
    out: list[str] = []
    for index, sentence in enumerate(split_sentences(text)):
        if keyword not in sentence:
            continue
        block = [sentence]
        for following in split_sentences(text)[index + 1:index + 4]:
            if any(other in following for other in others_upper):
                break
            block.append(following)
            if len(" ".join(block)) > MAX_SENTENCE:
                break
        joined = " ".join(block)
        if joined not in out:
            out.append(joined)
        if len(out) >= limit:
            break
    return out


def classify_stage(sentences: Iterable[str]) -> str:
    """已完成交割 / 已签约未交割 / 源里没说明 - from the filing's own verbs.

    Founder rule 4. Measured on the real 10-Q: Scivita says 「completed our acquisition」 on 2026-08-24, TingSN says
    「entered into a definitive agreement」 on 2026-09-11 and 「expected to close during the fourth quarter of 2026」.
    Reading the headline would conflate them; reading the verbs does not.
    """
    joined = " ".join(sentences).lower()
    if any(marker in joined for marker in _COMPLETED):
        return "已完成交割"
    if any(marker in joined for marker in _SIGNED):
        return "已签约未交割"
    return "源里没说明"


def mentions(text: str, names: Iterable[str]) -> list[Mention]:
    """Every name found, with its count and sentences. Names absent from the filing are omitted, not zeroed."""
    wanted = [name for name in names if name]
    out: list[Mention] = []
    for name in wanted:
        count = text.count(name)
        if not count:
            continue
        out.append(Mention(name=name, count=count,
                           sentences=sentences_around(text, name, others=wanted)))
    return out
