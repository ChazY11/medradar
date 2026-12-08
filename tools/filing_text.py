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


def text_of(raw: str) -> str:
    """The filing's readable text. Tags out, entities decoded, whitespace collapsed."""
    without_tags = re.sub(r"<[^>]+>", " ", raw)
    decoded = html.unescape(without_tags)
    return re.sub(r"\s+", " ", decoded).strip()


def fetch(url: str, *, timeout: float = 90.0) -> str:
    """The filing's bytes as text. SEC requires a user agent that identifies the caller."""
    request = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept": "text/html"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")


def split_sentences(text: str) -> list[str]:
    """Sentences, split on a full stop followed by a capital. A 10-Q paragraph is one long line otherwise."""
    parts = _SPLIT.split(text)
    return [part.strip() for part in parts if part.strip()]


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
