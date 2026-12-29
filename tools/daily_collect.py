#!/usr/bin/env python3
"""MedRadar Daily: fetch today's real medtech events from four primary sources into one dated brief.

Round 359, founder directive: 「先把第一份报纸印出来」.

**What this does, in order.** Fetch → normalise → deduplicate → classify → link to the existing档案 → write one
dated JSON file. It never invents an item: every record carries the URL and the publication time the source gave it,
and a source that fails is recorded as failed rather than silently omitted.

**The four sources, measured reachable from this box on 2026-12-06:**

    MedTech Dive RSS    https://www.medtechdive.com/feeds/news/                         200
    SEC EDGAR 8-K       https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&output=atom   200
    openFDA 510(k)      https://api.fda.gov/device/510k.json                            200
    ClinicalTrials v2   https://clinicaltrials.gov/api/v2/studies                       200

**No language model is called here, and that is a measured decision rather than a preference**: no DeepSeek (or any
other) API key exists on this host - checked in `/srv/medradar/.env`, `/srv/medradar/intel/.env`, `/root/.env`,
`/etc/medradar.env`, the process environment and the running service's `environ`, all empty. The founders' instruction
is 使用 DeepSeek 进行筛选、分类、去重和摘要; until a key exists, this script does the four jobs with rules that can be
read and checked, and `--llm` is the hook where the model goes. A briefing that prints with rules today is worth more
than a pipeline that waits for a key, and the rule-based version states its own method on the page.

**Deduplication is by event identity, not by title.** Two sources reporting the same FDA approval are one event: the
key is `(normalised company, event kind, identifier)` when an identifier exists (a K or P number, an NCT id, an
accession), and falls back to a normalised title slug when it does not. The surviving record keeps every source URL,
so the page can show 「同一件事有 3 条来源」 instead of printing it three times.

Usage:

    python tools/daily_collect.py                       # today, write data/radar/daily/<date>.json
    python tools/daily_collect.py --date 2026-12-06
    python tools/daily_collect.py --stdout              # print, write nothing
    python tools/daily_collect.py --offline-selftest    # no network: prove the shaping and dedupe rules

Exit codes: 0 wrote a brief, 1 every source failed, 2 bad invocation.
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Iterable
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
UA = "MedRadar-Daily/1.0 (medtech intelligence; contact@medradar.icu)"
TIMEOUT = 30

#: Event kinds, in the order the page treats them. Merger and approval outrank a routine registration because the
#: founder's ranking rule puts 「大型并购、关键技术授权、新型医疗器械审批、重大临床结果和重要监管变化」 above
#: 「大量重复、低价值的注册数据」.
#: Founder ranking rule, in order: 并购 > 关键技术授权 > 新型医疗器械审批 > 重大临床结果 > 重要监管变化.
#: Round 374: an FDA 510(k) clearance **is** a 新型医疗器械审批, so it shares the approval tier. It used to sit at
#: 4, below regulatory at 3, which inverted the list - a new device reaching the US market ranked under a coverage
#: policy change. Ties inside a tier are broken by the model importance.
KIND_ORDER = {
    "merger": 0,
    "licensing": 1,
    "approval": 2,
    "clearance": 2,
    "clinical": 3,
    "regulatory": 4,
    "trial": 5,
    "adverse_event": 5,
    "other": 6,
}
KIND_LABEL = {
    "merger": "并购与交易",
    "approval": "审批与批准",
    "clinical": "临床与科研",
    "regulatory": "监管变化",
    "clearance": "器械清关",
    "trial": "临床试验",
    "adverse_event": "不良事件",
    "other": "其他",
}

MERGER_WORDS = ("acquir", "merger", "to buy", "buyout", "takeover", "deal to", "stake", "divest", "spin off",
                # Round 500. **The word lists were English-only, and the collector writes Chinese titles itself.**
                #
                # Measured 2026-12-08: **11 of 37 items were `other`**, and one of them was
                # 「Microbot Medical Inc. 重大协议：On December 1, 2026, …」 — a title this file builds, containing the
                # phrase 「重大协议」, classified as `other` because no Chinese term was in any list. A material
                # agreement belongs in 并购与交易, where a reader looks for deals.
                #
                # The Hong Kong lane is Chinese by nature and was hit hardest; 微創醫療's 「復牌進度」 sat in `other`
                # for the same reason.
                "重大协议", "重大協議", "收购", "收購", "合并", "合併", "剥离", "剝離", "出售", "签署", "簽署",
                "并购", "併購", "股权", "股權", "作价", "作價")
APPROVAL_WORDS = ("fda approv", "approval", "approved", "clearance", "510(k)", "pma", "ce mark", "authoriz")
CLINICAL_WORDS = ("trial", "study", "endpoint", "efficacy", "safety result", "phase", "cohort")
REGULATORY_WORDS = ("recall", "warning letter", "guidance", "rule", "policy", "reimbursement", "medicare")


def _newest_of(items: list[dict[str, Any]]) -> str:
    """The newest publication date among these rows, or "" when none carries one.

    Not the same question as the row count: a source can hand back ten rows and every one of them be a week old. That
    is what a stopped publication looks like from inside, and it is the fact round 406 puts on the page.
    """
    stamps = []
    for item in items:
        stamp = _day_of(str(item.get("published_raw") or ""))
        if stamp:
            stamps.append(stamp)
    return max(stamps) if stamps else ""


def _dataset_date_of(items: list[dict[str, Any]]) -> str:
    """The publisher's own dataset date, when any row carries one, else "".

    Only openFDA reports this (`meta.last_updated`). It answers a question `_newest_of` cannot: a source can hand back
    ten rows whose newest is two weeks old, and the reader needs to know whether that is because the publisher
    stopped or because we asked for an old window.
    """
    for item in items:
        value = str(item.get("dataset_updated") or "").strip()
        if value:
            return _day_of(value) or value
    return ""


def _day_of(raw: str) -> str:
    """A `YYYY-MM-DD` day from whatever a source publishes, or "" when it cannot be read.

    Sources do not agree on a format: openFDA and ClinicalTrials send `2026-11-22`, MedTech Dive sends
    `Wed, 02 Dec 2026 14:49:19 -0500`, the exchange sends `2026-12-01`. Measured 2026-12-07: without this, `news`
    reported its own newest as the whole RFC-822 string, which compares as text against a date and always loses.
    """
    text = raw.strip()
    if not text:
        return ""
    if len(text) >= 10 and text[4:5] == "-" and text[7:8] == "-":
        return text[:10]
    # RFC 822 / 1123: 「Wed, 02 Dec 2026 14:49:19 -0500」. `email.utils` handles the offsets and the weekday prefix.
    try:
        from email.utils import parsedate_to_datetime

        parsed = parsedate_to_datetime(text)
        if parsed is not None:
            return parsed.date().isoformat()
    except Exception:  # noqa: BLE001 - an unparseable date is unknown, never guessed
        return ""
    return ""


def _clean(text: str) -> str:
    """Strip tags and entities from a feed snippet. Feeds embed whole figures."""
    # Decode entities first so encoded markup (e.g. &lt;i&gt;) is stripped too.
    value = html.unescape(text or "")
    value = re.sub(r"</?[A-Za-z][^>]*>", " ", value)
    value = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", value)
    return re.sub(r"\s+", " ", value).strip()


def _get(url: str, *, accept: str = "") -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers={"User-Agent": UA, **({"Accept": accept} if accept else {})})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            raw = response.read()
            if response.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            return response.status, raw
    except urllib.error.HTTPError as error:
        return error.code, b""
    except Exception:  # noqa: BLE001 - a dead source is a status, not a crash
        return 0, b""


def classify(text: str) -> str:
    """Which kind of event this is, from its own words. A rule, not a judgement - the page says so."""
    low = (text or "").lower()
    if any(word in low for word in MERGER_WORDS):
        return "merger"
    if any(word in low for word in APPROVAL_WORDS):
        return "approval"
    if any(word in low for word in CLINICAL_WORDS):
        return "clinical"
    if any(word in low for word in REGULATORY_WORDS):
        return "regulatory"
    return "other"


def slug(text: str) -> str:
    low = re.sub(r"[^a-z0-9]+", "-", (text or "").lower())
    return low.strip("-")[:80]


def event_key(item: dict[str, Any]) -> str:
    """Identity for deduplication - the same approval from two sources is one event."""
    for field in ("k_number", "pma_number", "nct_id", "accession"):
        if item.get(field):
            return f"{item.get('source_kind')}:{field}:{item[field]}"
    return f"title:{slug(item.get('title') or '')}"


# --------------------------------------------------------------------------------------------------------------- sources


def source_medtech_dive() -> list[dict[str, Any]]:
    """Secondary but real: an industry outlet, each item carrying its own URL and publication time."""
    status, raw = _get("https://www.medtechdive.com/feeds/news/")
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    root = ElementTree.fromstring(raw)
    out = []
    for item in root.iter("item"):
        title = _clean(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        if not title or not link:
            continue
        summary = _clean(item.findtext("description") or "")
        published = (item.findtext("pubDate") or "").strip()
        # Round 481. **A headline is not a source.** When the feed gives us nothing but a translation of the title,
        # the article's own figure-bearing sentences are read and kept beside it. Bounded: one request per item, a
        # five-second pause between them for the outlet's `Crawl-delay`, and an empty string on any failure.
        # Round 488. **No condition at all: every news item gets its body read.**
        #
        # K-61 recorded 4 of 10 fetches returning "" inside a run and 400-500 characters outside it. Instrumenting the
        # run showed **8 calls, not 10** - two items were skipped by the guard, and the day's top row was one of them.
        # Measured why: MedTech Dive's RSS `<description>` is not a blurb, it is **404 characters of the article
        # body** carrying 「planned $14.5 billion acquisition of Penumbra」, so `_FIGURE` matched and the fetch was
        # skipped. But that same description says 「has agreed to buy … for $750 million」 **after character 400**, and
        # `summary[:400]` had already cut it - so `_deal_stage` found no marker and the row read 「源里没说明」 while
        # its own stored text carried 已签约未交割.
        #
        # Two guards were tried and both were wrong in the same direction: they decided, from a truncated string,
        # whether the untruncated string was worth reading. Ten fetches at the outlet's own `Crawl-delay` cost two more
        # requests than eight, and that is the whole price.
        figures = ""
        if link.startswith("http"):
            figures = _body_figures(link)
            if figures:
                summary = (summary + " " + figures).strip()
        out.append({
            "source": "MedTech Dive",
            "source_kind": "news",
            "title": title,
            "summary": summary[:400],
            # Round 482. **Kept as its own field, because the model's summary overwrites `summary`.**
            # Measured 2026-12-08 after round 481: the body figures reached the model, the judgement cited 145亿 and
            # survived the guard - and the displayed summary was the model's own 28-character line, so the reader
            # never saw `$750 million`. The figures are the article's own sentences, so the page prints them as what
            # they are rather than folding them into a summary the model will replace.
            "source_figures": figures[:300],
            "url": link,
            "published_raw": _day_of(published) or published,
            "kind": classify(title + " " + summary),
        })
    return out


_FIGURE = re.compile(r"[\u00a5$]\s?[\d,.]+|[\d,.]+\s*(?:%|percent|billion|million|\u4ebf|\u4e07)")

#: Round 481. **The outlet serves curl and refuses urllib, with the same User-Agent.** Measured 2026-12-08 against
#: MedTech Dive: `curl -A "MedRadar/1.0 (+https://medradar.icu; research contact@medradar.icu)"` returned **200** and
#: 205,133 bytes; `urllib.request` with that same UA and `Accept: text/html` returned **403** both on this box and on
#: Windows. `robots.txt` allows `/news/` and asks for `Crawl-delay: 5`, so the page is crawlable and the refusal is
#: about the client, not the path. Shelling out to curl is uglier than urllib and it is the thing that works.
#:
#: The delay is not optional: the same robots.txt line is the site's stated condition, and we honour it.
_BODY_UA = "MedRadar/1.0 (+https://medradar.icu; research contact@medradar.icu)"
_BODY_PAUSE = 5.0


def _body_figures(url: str, *, limit: int = 3, timeout: float = 25.0) -> str:
    """The sentences of a news article that carry a figure, or "" when the body cannot be read.

    Round 481. **The RSS description is a one-line translation of the headline.** Measured 2026-12-08 on MedTech Dive's
    feed: the five items' `summary` fields were 14, 20, 14, 16 and 18 characters — 「波科为收购Penumbra出售外周栓塞
    弹簧圈业务」 — so the model was asked to judge a story and handed its own headline back.

    The consequence was measured on the same day's top row. The model wrote 「为145亿美元收购」, the grounding guard
    dropped it as not-in-source (correctly — the source had no figure), and the page told the reader
    「模型给过一条，但它引用了标题里没有的 145」. The article body, 52,323 characters, says
    「Boston Scientific's planned **$14.5 billion** acquisition of Penumbra」 and 「**$750 million** in cash」. The fact
    was true, our own text lacked it, and a correct judgement was withheld.

    Round 459 made the same repair for SEC filings. This is the news half: read the body, keep only the sentences that
    state a number, and let them join the grounding text. Nothing is summarised and nothing is paraphrased — the
    sentences are the article's own.

    Returns "" on any failure, so a blocked or slow outlet costs nothing but the empty string.
    """
    try:
        import subprocess as _subprocess
        import time as _time
        from pathlib import Path as _Path
        import sys as _sys

        _here = str(_Path(__file__).resolve().parent)
        if _here not in _sys.path:
            _sys.path.insert(0, _here)
        import filing_text

        completed = _subprocess.run(
            # Round 482b. **The feed's links are pre-redirect.** Measured 2026-12-08: /news/jj-launches-monarch-...-/
            # answers **301** to .../876523/, and without -L curl returns 0 bytes - so 9 of the day's 10 articles
            # looked like "this page has no figures" when they had simply not been followed. With -L the same page
            # is 204,500 bytes and carries 「Auris Health, which J&J bought for .4 billion in 2019」.
            ["curl", "-sSL", "--max-time", str(int(timeout)), "-A", _BODY_UA, url],
            capture_output=True, timeout=timeout + 10)
        raw = completed.stdout.decode("utf-8", "replace")
        if len(raw) < 400:
            return ""
        body = filing_text.text_of(raw)
        # Round 527b. **The site's own sentences are not the article's.**
        #
        # `text_of` now drops `<nav>`, `<script>` and friends, which removed the menu and the inline JS. What survived
        # and was measured on the live page the same hour: 「An article from Dive Brief …」, 「Skip to main content
        # CONTINUE …」, 「… | MedTech Dive Skip to main content」. Those are chrome inside ordinary `<p>`/`<a>` tags, so a
        # tag-level filter cannot see them; they have to be recognised by their words.
        #
        # Only whole chrome phrases are removed, so a sentence that merely mentions a site name survives.
        # Round 528. **The rest of the chrome, measured from the bytes rather than guessed.**
        #
        # Read `/srv/medradar/r.html` for the Relief Cardiovascular piece and the leading 240 characters are:
        #
        #     Relief Cardiovascular raises $62M for heart failure clinical trials | MedTech Dive Skip to main content
        #     CONTINUE TO SITE ➞ Informa TechTarget | BioPharma Dive Healthcare Dive Xtelligent Health IT Explore our
        #     brands An Informa TechTarget Publication People also ask Loading questions... An article from Dive Brief
        #     Relief Cardiovascular raises $62M for …
        #
        # A `<title>`, a brand menu, a "people also ask" widget, then the headline again, then the article. Every one of
        # those is inside an ordinary element, so only the words identify them.
        for phrase in ("An article from ", "Dive Brief: ", "Dive Brief ", "Skip to main content",
                       "CONTINUE READING", "CONTINUE TO SITE", "Advertisement", "Sign up for ",
                       "Subscribe to ", "Informa TechTarget", "BioPharma Dive", "➞",
                       "| MedTech Dive", "| Healthcare Dive", "| BioPharma Dive",
                       "Healthcare Dive", "Xtelligent Health IT", "Xtelligent Healthcare",
                       "Xtelligent", "Explore our brands", "An Informa TechTarget Publication",
                       "People also ask", "Loading questions...", "Loading questions"):
            body = body.replace(phrase, " ")
        body = body.replace("| MedTech Dive", " ").replace(" - MedTech Dive", " ")
        body = " ".join(body.split())
        # Round 528b. **Cut to where the article actually starts, structurally rather than by word list.**
        #
        # Measured after 528 on the live page: one row still read
        # 「$62 Relief Cardiovascular raises $62M for heart failure clinical trials | An Publication Relief Ca…」.
        # Stripping brand names one at a time leaves fragments of the names it only partly matched, and the next outlet
        # will have different ones.
        #
        # The structure is constant though: these pages print the headline, then a run of chrome, then **the headline
        # again** before the body. So if the opening reappears inside the first 600 characters, the body starts at that
        # second occurrence. No word list, and nothing per-outlet to maintain.
        _head = body[:60].strip()
        if len(_head) >= 25:
            _again = body.find(_head, 1, 600)
            if _again > 0:
                body = body[_again:].strip()
        kept: list[str] = []
        for sentence in filing_text.split_sentences(body):
            if 40 <= len(sentence) <= 300 and _FIGURE.search(sentence):
                kept.append(sentence)
            if len(kept) >= limit:
                break
        _time.sleep(_BODY_PAUSE)
        return " ".join(kept)[:600]
    except Exception:  # noqa: BLE001 - an unreadable article keeps the headline-only summary
        return ""


def source_sec_8k(names: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Primary: a company's own filing, **filtered to companies this register knows**.

    Measured 2026-12-06: the unfiltered current-8-K feed returned **100 filings, of which 101 became `regulatory`
    items dominated by casinos, a marine-engine maker and two AI startups** - 93% of the day's brief was companies
    that have nothing to do with medical devices. The founder's ranking rule forbids letting volume outrank
    relevance, so a filing is kept only when its own company name hits the register. That is the same match the
    entity link uses, doing double duty as the filter.
    """
    status, raw = _get("https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&output=atom&count=100")
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    root = ElementTree.fromstring(raw)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for entry in root.findall("a:entry", ns):
        title = _clean(entry.findtext("a:title", "", ns))
        link = ""
        for candidate in entry.findall("a:link", ns):
            if candidate.get("rel") in (None, "alternate"):
                link = candidate.get("href") or ""
                break
        updated = entry.findtext("a:updated", "", ns)
        if not title or not link:
            continue
        # `8-K - CENTURY CASINOS INC /CO/ (0000911147) (Filer)` -> the name between the prefix and the CIK.
        company = re.sub(r"^8-K\s*-\s*", "", title)
        company = re.sub(r"\s*\(0\d{9,}\)\s*\(Filer\)\s*$", "", company).strip()
        if names:
            match, duns = link_entity(company, names)
            if not match:
                continue
            out.append({
                "source": "SEC EDGAR 8-K",
                "source_kind": "filing",
                        # Round 461c. **The title and the summary are read together, or the model judges a title against a
                # template.** Measured after the first version: the title said 「重大协议：… At Market Issuance Sales
                # Agreement」 while summary still said 「8-K 本身只说明公司报告了重大事项」, so the model wrote
                # 「未披露发行规模与资金用途」 about a filing that states ,000,000 - and the row stayed hollow.
                # Round 464. **A later key wins in a dict literal, so the literal summary overwrote the read one.**
                # Measured: `_filing_read` set both `title` and `summary`, the spread put them in, and the explicit
                # `"summary":` two lines below replaced it with the template - so the model was handed
                # 「8-K 本身只说明公司报告了重大事项」 while the title said 「重大协议」, wrote 「未披露可发行规模」, and
                # the exit guard from round 463 saw no figure in `original_text` and correctly stayed silent. The
                # guard was right; the input was empty. The spread now comes last.
                "url": link,
                "published_raw": _day_of(updated) or updated,
                "kind": "regulatory",
                "company": company,
                **_filing_read(company, link),
            })
            continue
        out.append({
            "source": "SEC EDGAR 8-K",
            "source_kind": "filing",
            "title": title,
            "summary": "",
            "url": link,
            "published_raw": _day_of(updated) or updated,
            "kind": "regulatory",
        })
    return out


def source_openfda_510k(since: str, until: str | None = None) -> list[dict[str, Any]]:
    """Primary: the clearance itself, with its own decision date and its K number as identity.

    Measured 2026-12-06: openFDA's date-range search syntax (`decision_date:[20260101+TO+20261231]`) did not answer
    through this client, and a bare `decision_date:<day>` returned 404. `sort=decision_date:desc` works, so the
    window is applied here instead of in the query - and the newest decision in the whole feed was 2026-11-22, which
    is why the window is a number of days rather than "today".

    **Round 403, measured again and found margin-zero.** On 2026-12-07 the feed's newest decision was *still*
    2026-11-22 - the source had published nothing for fifteen days - and a fourteen-day cutoff lands on 2026-11-23,
    one day too late:

        since=2026-12-07  -> cutoff 2026-11-23  ->  0 rows
        since=2026-12-06  -> cutoff 2026-11-22  ->  1 row
        since=2026-12-01  -> cutoff 2026-11-17  -> 73 rows

    So the window has to survive a source's publishing gap, not just cover the weekend. Thirty days does that and
    still bounds the rows; the `published_raw` on every row is what keeps them from being read as today's news.
    """
    status, raw = _get("https://api.fda.gov/device/510k.json?sort=decision_date:desc&limit=100")
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    payload = json.loads(raw)
    # Thirty days, not fourteen: measured 2026-12-07, a fourteen-day cutoff landed one day past the newest decision in
    # a feed that had been silent for fifteen days, and the lane reported 0. See the docstring for the three readings.
    cutoff = (dt.date.fromisoformat(since) - dt.timedelta(days=CLEARANCE_LOOKBACK_DAYS)).isoformat()
    end = until or since
    out = []
    dataset_updated = str((payload.get("meta") or {}).get("last_updated") or "")[:10]
    for row in payload.get("results") or []:
        k = str(row.get("k_number") or "").strip()
        decided = str(row.get("decision_date") or "").strip()
        if not k or not decided or decided < cutoff or decided > end:
            continue
        applicant = str(row.get("applicant") or "").strip()
        device = str(row.get("device_name") or "").strip()
        out.append({
            "source": "openFDA 510(k)",
            "source_kind": "clearance",
            "title": f"{applicant} 获 510(k) 清关：{device}" if applicant else f"510(k) 清关：{device}",
            "summary": f"K 号 {k} · 决定日 {decided} · 产品码 {row.get('product_code') or ''}",
            "url": f"https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID={k}",
            "published_raw": decided,
            "kind": "clearance",
            "k_number": k,
            # Round 532c. **The code was written into summary, which the model then rewrites.**
            #
            # Measured 2026-12-09: ttach_product_codes found **0 of 10** clearances, because the summary the 510(k)
            # builder wrote - 「K 号 K261750 · 决定日 2026-11-27 · 产品码 QIH」 - had been replaced by the model's own
            # 25-character Chinese sentence, and product_code was never a field of its own. The code has to be
            # captured at collection time, before anything else is allowed to touch the row.
            "product_code": str(row.get("product_code") or "").strip().upper(),
            "company": applicant,
        })
    # Newest first, then capped. The rest stay in the store for the query pages.
    out.sort(key=lambda row: str(row.get("published_raw") or ""), reverse=True)
    # Round 408. Measured 2026-12-07: openFDA reports `meta.last_updated: 2026-11-23` while the brief ran on 12-07 -
    # the dataset itself had been frozen for fourteen days. The weekday pattern makes it unambiguous: 11-16 to 11-20
    # carry 10, 15, 17, 13 and 26 decisions, and every day from 11-23 onward carries zero. That is upstream, not ours,
    # and it is a different statement from 「we read ten rows and they are old」: the rows are old because the publisher
    # stopped, and no amount of polling changes it. Recorded so the page can say which.
    for row in out[:CLEARANCE_SURFACE]:
        row["dataset_updated"] = dataset_updated
    return out[:CLEARANCE_SURFACE]


#: How far back a clearance window reaches from the brief date. Fourteen days was margin-zero against a source that
#: publishes on its own schedule: measured 2026-12-07 the newest 510(k) decision was fifteen days old, and a fourteen-day
#: cutoff missed it by one day, so the lane reported 0 rows next to four lanes with content.
CLEARANCE_LOOKBACK_DAYS = 30
#: Round 572. Measured 2026-12-09: MHRA produced 11 alerts in the last 7 days, Health Canada 3. Five days of lookback
#: is enough to cover a weekend without re-printing a fortnight of the same notices every morning; the brief's own
#: repeat detection then keeps them from reappearing a second time.
MHRA_LOOKBACK_DAYS = 7
MHRA_SURFACE = 20
HEALTH_CANADA_LOOKBACK_DAYS = 7
#: P0 (2026-12-29, Z-0739-2027). The earlier design deduped by recalling_firm and stopped at six firms ordered by
#: first_observed_at DESC. In the 12-22..12-29 window 24 firms had recalls and Mindray DS USA (BeneVision CMS,
#: Z-0739-2027, posted 2026-12-22, first observed 2026-12-25T11:43:50Z, admission FEED / HIGH_RELEVANCE 9.5) ranked
#: 16th, so it never reached the brief on any day. One firm can have several distinct recalls (recall number,
#: product, date, reason differ) and all of them are kept. Now: dedupe by recall number, never by firm; order by
#: FDA's own event_date_posted (newest first); RECALL_SURFACE is only a guard, not an editorial cut.
RECALL_LOOKBACK_DAYS = 7
RECALL_SURFACE = 200
#: PHASE II: MAUDE reports arrive late (date_received lags the event), so a brief looks back 14 days;
#: one row per manufacturer+brand family, top 4 families, scanning at most this many report rows.
MAUDE_LOOKBACK_DAYS = 30
MAUDE_SURFACE = 4
MAUDE_SCAN_LIMIT = 6000
#: Round 584. Measured 2026-12-09: 62 mainland announcements in seven days, of which roughly 5 were paperwork. 8 is a
#: day's worth of real registrations at this rate and keeps the lane from dominating a 44-item brief.
CNINFO_LOOKBACK_DAYS = 3
CNINFO_SURFACE = 8

#: How many clearances one brief may carry. Measured 2026-12-07: widening the window to thirty days let all
#: \limit=100\ rows through, and a hundred clearances is not a brief - the same editorial choice as TRIAL_SURFACE.
CLEARANCE_SURFACE = 10

#: How far back a trial window reaches from the brief date. Measured 2026-12-07 07:00, the value the brief used:
#:
#:     since=2026-12-07  ->  0 rows
#:     since=2026-12-06  ->  0 rows
#:     since=2026-12-04  -> 50 rows
#:
#: **A 07:00 brief that asks for its own date gets a day that has barely begun** - the same defect `HKEX_LOOKBACK_DAYS`
#: was written for in round 371, still present for the other date-scoped sources. A Monday brief with no trials in it
#: is indistinguishable on the page from a week with no trials, which is why the window has to reach back.
#: Three days, not seven. Measured 2026-12-07: a seven-day window brought **50** trials into a 66-item brief -
#: 51 of 66 rows were registration data, which is the 「低价值的注册数据」 the founder said must not dominate.
#: Three days is Friday to Monday, which is the weekend a Monday brief actually has to cover.
TRIAL_LOOKBACK_DAYS = 3

#: How many trial registrations one brief may carry. Measured 2026-12-07: `pageSize=50` means the window cannot bound
#: the volume, and 43 of 66 rows were trials when it was left open. Ten is enough to show the lane is alive without
#: letting registration data become the brief.
TRIAL_SURFACE = 10


def source_clinicaltrials(since: str, until: str | None = None) -> list[dict[str, Any]]:
    """Primary: a registered study, with its NCT id and first-posted date.

    The window reaches back `TRIAL_LOOKBACK_DAYS` from the brief date so a Monday includes the Thursday and Friday
    registrations it would otherwise miss. Rows older than that are still returned by the API and are dropped here
    against the true `since`, so a brief never claims a study is newer than it is.
    """
    import datetime as _dt

    try:
        back = (_dt.date.fromisoformat(since) - _dt.timedelta(days=TRIAL_LOOKBACK_DAYS)).isoformat()
    except ValueError:
        back = since
    end = until or since
    # Round 525. **The trial lane was carrying drug trials into a device brief.**
    #
    # Measured 2026-12-09: of the day's two `trial` items, one was 「Comparison of Monitoring Systems During Sleep」 and
    # the other was Amimestrocel's phase II/III in diabetic nephropathy - a cell therapy. Measured against the API
    # without a filter, **4 of the newest 5 studies were `DRUG`**; with the device condition the newest were **5 of 5
    # device**. The page is a device product, and a drug trial is not a device R&D signal.
    #
    # **The two conditions go in one `filter.advanced`, joined by AND.** A second `filter.advanced` parameter answered
    # **HTTP 400** — measured, and it would have taken the whole lane down at 07:00 with no brief-side warning beyond a
    # failed source. `urllib.parse.quote` encodes the brackets, which the API accepts.
    url = ("https://clinicaltrials.gov/api/v2/studies?pageSize=50&filter.advanced="
           + urllib.parse.quote(f"AREA[StudyFirstPostDate]RANGE[{back},{end}] AND AREA[InterventionType]DEVICE"))
    status, raw = _get(url)
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    payload = json.loads(raw)
    out = []
    for study in payload.get("studies") or []:
        proto = (study.get("protocolSection") or {})
        ident = proto.get("identificationModule") or {}
        nct = str(ident.get("nctId") or "").strip()
        if not nct:
            continue
        title = str(ident.get("briefTitle") or "").strip()
        sponsor = str(((proto.get("sponsorCollaboratorsModule") or {}).get("leadSponsor") or {})
                       .get("name") or "").strip()
        # Round 403. `statusModule` lives **inside `protocolSection`** in ClinicalTrials v2, not at the study's top
        # level. Reading it from `study` returned {} for every row, so `published_raw` was always empty - measured
        # 2026-12-07: four different `since` values all produced rows with `published_raw = ''`. An undated row cannot
        # be age-labelled, and the daily brief's own 「这条不是 X 的」 notice depends on that date.
        status_module = (proto.get("statusModule") or {})
        published = str(status_module.get("studyFirstPostDateStruct", {}).get("date") or "")
        if published and published[:10] > end:
            continue
        out.append({
            "source": "ClinicalTrials.gov",
            "source_kind": "trial",
            "title": title or nct,
            "summary": f"申办方 {sponsor}" if sponsor else "",
            "url": f"https://clinicaltrials.gov/study/{nct}",
            "published_raw": published,
            "kind": "trial",
            "nct_id": nct,
            "company": sponsor,
        })
    # Round 403. `pageSize=50` is the real cap, not the window: measured 2026-12-07, a three-day window still
    # returned 50 rows and a 66-item brief was 43 trials - the 「低价值的注册数据」 the founder said must not dominate a
    # ten-minute read. Registration is the highest-volume, lowest-value lane, so the brief keeps only the newest
    # `TRIAL_SURFACE` rows and the rest stay in the store for the query pages, which is where somebody looking for a
    # specific trial goes.
    out.sort(key=lambda row: str(row.get("published_raw") or ""), reverse=True)
    out = out[:TRIAL_SURFACE]
    # The rows are **not** re-filtered against `since` - the same choice `source_hkex` makes. That is the same choice `source_hkex` makes, for the same reason: a Monday brief has to carry the
    # Thursday and Friday registrations, and what stops one printing twice is the seen-index, which marks the later
    # appearance 往期 with its first date. Re-filtering here would make the wider request buy nothing - measured
    # 2026-12-07: with the filter in place, `since=2026-12-07` still returned 0 rows while `since=2026-12-04` returned
    # 10, which is exactly the shape the lookback was added to fix.
    return out


#: Which sources can answer a question about a past date. `True` means the request itself is date-scoped, so a
#: backfilled day returns what really happened then; `False` means the source only publishes a current window, so
#: a backfilled day carries the snapshot taken on the run date. Measured 2026-12-06, one request each.
#: How far back the exchange window reaches from the brief date. The exchange publishes on its own schedule and
#: a morning brief for a Monday has to carry the Friday filing. Repeat appearances across days are what the
#: seen-index is for: day one prints it, day two marks it 往期 with its first date.
HKEX_LOOKBACK_DAYS = 7

DATE_AWARE = {
    "trial": True,       # filter.advanced=AREA[StudyFirstPostDate]RANGE[back,end]
                    # Round 403: registration is the highest-volume, lowest-value lane. Measured 2026-12-07, a
                    # three-day window still returned 50 rows because pageSize=50 is the real cap, so a 66-item
                    # brief was 43 trials - the 「低价值的注册数据」 the founder said must not dominate.
    "clearance": True,   # decision_date sorted desc, narrowed by a cutoff in this file
    "hkex": True,        # collect(start=, end=) - a real window, so a backfilled day is really that day
    "filing": False,     # EDGAR "current" listing, no date parameter
    "news": False,       # the outlet publishes one current feed
    # Round 572. Both collect(days=N) honour a real window and carry the regulator's own published date, so a
    # backfilled day returns what was published then - measured 2026-12-09: MHRA 8 alerts over 14 days, Health Canada
    # 3 rows, each with public_timestamp / Last updated.
    "mhra": True,
    "health_canada": True,
    # The store carries irst_observed_at, so a backfilled day returns what had been seen by then.
    "recall": True,
    "cninfo": True,
    "fda_alerts": True,
    # PHASE II: MAUDE report date_received is a real window (YYYYMMDD), lookback 14 days.
    "maude": True,
}

def source_hkex(since: str, until: str | None = None) -> list[dict[str, Any]]:
    """港交所披露易: a Chinese-language **primary** source for Chinese device makers.

    Founder acceptance criterion says 全球, and until this function existed all four sources were American - MedTech
    Dive, EDGAR, openFDA and ClinicalTrials. A Chinese R&D director reading a brief with no Chinese filing in it is
    reading about somebody else's market.

    Reuses `medradar.intelligence.events.hkex`, which already carries the measured network boundaries rather than
    working around them: `www.nmpa.gov.cn` answers 412, `www.szse.cn` resets the connection, `www1.hkexnews.hk`
    answers 200. So this covers **Hong Kong listed** device makers only - 微創、威高、啟明、沛嘉、歸創通橋、心通、康基、
    愛康、春立、時代天使 - and A-share names (邁瑞、聯影、樂普) have no channel here yet. That boundary is printed on the
    page, not buried.

    `until` defaults to `since`, so a daily run asks for a one-day window.
    """
    from medradar.intelligence.events import hkex

    # `announcements` documents 「`start`/`end` 用 YYYYMMDD」 and passes them straight through as `fromDate`/`toDate`.
    # Round 375: passing ISO dates with dashes made the exchange ignore the window and answer with whatever it liked -
    # measured 2026-12-06, a `2026-11-22 .. 2026-12-06` request returned a filing from **2025-11-02**. A window that is
    # silently not applied is worse than no window: the brief would print a year-old notice as today's.
    # A brief published at 07:00 asks for its own date, and that date has barely started - so a same-day window
    # answers 0 every morning. Measured 2026-12-06 on the box: hkex items=0 with the source healthy. The window
    # therefore looks **back**, which is what a morning paper is for: Monday's brief has to carry Friday's filing.
    end = until or since
    try:
        back = (dt.date.fromisoformat(since) - dt.timedelta(days=HKEX_LOOKBACK_DAYS)).isoformat()
    except ValueError:
        back = since
    start_arg = back.replace("-", "")
    end_arg = end.replace("-", "")
    try:
        events, status = hkex.collect(start=start_arg, end=end_arg)
    except Exception as error:                      # noqa: BLE001 - a source must not take the brief down
        raise RuntimeError(f"hkex: {type(error).__name__}: {error}") from error

    out: list[dict[str, Any]] = []
    for event in events:
        title = str(getattr(event, "title", "") or "").strip()
        if not title:
            continue
        kind = str(getattr(event, "kind", "") or "")
        evidence = list(getattr(event, "evidence", None) or [])
        url = str(getattr(evidence[0], "url", "") or "") if evidence else ""
        published = str(getattr(evidence[0], "published_at", "") or "") if evidence else ""
        # Belt and braces: the window is now passed in the format the exchange documents, and anything outside it is
        # dropped here rather than trusted. A source that ignores its own window must not be able to put a year-old
        # notice into today's brief - measured 2026-12-06, a request for 2026-11-22..2026-12-06 answered with a
        # 2025-11-02 filing.
        if published and not (back <= published[:10] <= end):
            continue
        # `normalise` builds the `sources` list itself from a flat `source`/`url` pair - every other source in this
        # file returns that shape. Round 375: returning a pre-built `sources` list raised
        # `KeyError: 'source'` at the first event and took the whole run down, because `normalise` reads it eagerly.
        # Round 621. **`getattr(event, "company", "")` is always empty for this source.**
        #
        # Measured 2026-12-10: `hkex.events_from_records` puts the company in `entities` with
        # `role="subject"` and never sets an attribute called `company`, so `daily/2026-12-10.json`
        # carried `company=""` for every HKEX row — including `歸創通橋：有關建議收購目標公司股權…`,
        # an `importance=4` acquisition notice whose subject we hold. The page therefore showed the
        # news with no way to reach the company.
        _companies = [str(getattr(e, "name", "") or "").strip()
                      for e in (getattr(event, "entities", None) or [])
                      if str(getattr(e, "role", "")) == "subject"]
        _company = next((c for c in _companies if c), "")
        out.append({
            "kind": _hkex_kind(kind),
            "source": "港交所披露易",
            "url": url,
            "title": title,
            # The listing name, from the announcement itself. Not a resolved registry entity: this
            # issuer is not in the US UDI register, so `entity_context` stays empty and the page must
            # say「we have the name but no device readings for it」rather than staying silent.
            "company": _company,
            "entity_name": _company,
            "published_raw": published[:10],
            "identifier": f"hkex:{getattr(event, 'entity_key', '') or title}",
        })
    # The unresolved stock ids are recorded, not dropped: a target we could not resolve is a hole in coverage and the
    # page has to be able to say so.
    unresolved = [code for code, state in status.items() if "解析不出" in state]
    if unresolved:
        raise_coverage_note = ", ".join(unresolved)
        for item in out:
            item["coverage_note"] = f"未解析的港股代码: {raise_coverage_note}"
    return out


def _hkex_kind(kind: str) -> str:
    """Map their event kinds onto this brief's vocabulary."""
    return {
        "acquisition": "merger",
        "divestiture": "merger",
        "investment": "merger",
        "licensing": "licensing",
        "regulatory_approval": "approval",
        "corporate_change": "other",
    }.get(kind, "other")


def _regulator_items(events: Sequence[Any], *, label: str, prefix: str,
                     kind: str = "regulatory") -> list[dict[str, Any]]:
    """Turn regulator events into brief rows. Shared so MHRA and Health Canada cannot drift.

    Round 572. **The brief carried five lanes, and four of them were American.**

    Measured 2026-12-09 on the production database: the radar collects **23 sources**, and `daily_collect.SOURCES` used
    five of them — industry media, HKEX, EDGAR, openFDA 510(k), ClinicalTrials. Meanwhile `observation` held, in the
    last seven days:

        cninfo_announcements   62   (China, A-share filings)
        mhra_alerts            11   (UK MHRA medical-safety alerts)
        health_canada           3   (Canada device recalls)

    and none of them had ever appeared in a brief. The page's own 编辑说明 says 「它看不见欧盟、日本、中国大陆的监管
    数据库」 — true, and misleading about scale: it also did not see the two regulators worth 14 alerts that week which
    it *was* already collecting. The founder's criterion says 全球; a brief with no non-American regulator in it is
    not global, and the data to fix that was already in the store.

    The events come from the same `medradar.intelligence.events` modules the radar scheduler uses, so the network
    boundaries, tolerances and dedup keys are theirs, not a second copy.

    Round 572b. **MHRA's `medical_safety_alert` format covers medicines as well as devices.**

    Measured 2026-12-09: asking for 14 days without a text query returned 8 alerts, 3 of them 「Class 3/4 Medicines
    Recall」 — a tablet defect that says nothing about a device. `query="device"` was worse in the other direction: it
    cut 8 to 3 and dropped the insulin-pump and prefilled-syringe notices, because neither title contains the word.

    So the window stays wide and the **title prefix** filters, because MHRA's own naming is what distinguishes them:
    a medicines notice always opens with 「Class N Medicines」.
    """
    _MEDICINES_PREFIX = "Class "  # followed by the class digit and 「Medicines」, e.g. 「Class 4 Medicines Defect」
    out: list[dict[str, Any]] = []
    for event in events or []:
        title = str(getattr(event, "title", "") or "").strip()
        # MHRA prefixes its own titles with 「MHRA：」; strip that before the check, then decide.
        _bare = title.split("：", 1)[-1] if "：" in title else title
        if _bare.startswith(_MEDICINES_PREFIX) and "Medicines" in _bare[:40]:
            continue
        evidence = getattr(event, "evidence", None) or []
        url = ""
        if evidence:
            url = str(getattr(evidence[0], "url", "") or "")
        if not title or not url:
            continue
        day = str(getattr(event, "event_date", "") or "")[:10]
        out.append({
            "kind": kind,
            "source": label,
            "url": url,
            "title": title,
            "company": "",
            "published_raw": day,
            "identifier": f"{prefix}:{url}",
        })
    return out


def source_mhra(since: str, until: str | None = None) -> list[dict[str, Any]]:
    """英国 MHRA 医疗器械安全通告, via the radar's own collector.

    `days` is measured from the brief's own date, and looks **back** the same way the HKEX lane does: a 07:00 brief
    asks for a window that has barely started, so a same-day-only query answers 0 every morning.
    """
    from medradar.intelligence.events import mhra as _mhra

    try:
        span = (dt.date.fromisoformat(until or since) - dt.date.fromisoformat(since)).days
    except ValueError:
        span = 0
    days = max(MHRA_LOOKBACK_DAYS, span + 1)
    # query="" on purpose: ilter_format=medical_safety_alert already selects the alert type, and the
    # keyword filter only removed the notices whose titles happen not to use the word (see 572b above).
    end = until or since
    events = _mhra.collect(days=days, limit=MHRA_SURFACE, query="", today=_reference_datetime(end))
    return _bounded_daily_items(_regulator_items(events, label="英国 MHRA", prefix="mhra"), end)


def source_openfda_recall(since: str, until: str | None = None) -> list[dict[str, Any]]:
    """FDA 器械召回, read from the radar's own observation store.

    Round 573. **The brief listed a firm's lifetime recall count and never told you a new one had been filed.**

    Every archive block prints 「FDA 召回库里以该企业为召回方的记录 N 条（全部历史，不是近期…）」 — a cumulative figure
    from the register join. Meanwhile `openfda_recall` sat in `observation` with **29 rows in the last seven days**
    that the brief had never read: Cardiosave IABP balloon pumps, RayOne intraocular lenses, ButterflyBVM
    resuscitators. A development director reading about a company's risk profile gets the history and not the event.

    This lane reads the stored payload rather than re-fetching, because the scheduler already writes `recalling_firm`,
    `reason_for_recall`, `product_code` and `root_cause_description` into `observation_version.payload`. Reading it
    costs one indexed query; re-fetching would duplicate the scheduler's work and its rate limits.

    **Returns `[]` when the store is not where `MEDRADAR_RADAR_DIR` says it is** — the failure mode of round 572, where
    a manual run without that variable wrote a seen-index to the release directory. A source that silently answers
    wrong is worse than one that answers nothing, and the coverage banner reports an empty lane.
    """
    import sqlite3 as _sqlite3

    root = Path(os.environ.get("MEDRADAR_RADAR_DIR", "") or (ROOT / "data" / "radar"))
    store = root / "radar.db"
    if not store.is_file():
        return []
    try:
        back = (dt.date.fromisoformat(since) - dt.timedelta(days=RECALL_LOOKBACK_DAYS)).isoformat()
    except ValueError:
        back = since
    try:
        end_exclusive = (dt.date.fromisoformat(until or since) + dt.timedelta(days=1)).isoformat()
    except ValueError:
        end_exclusive = ""
    sql = (
        "SELECT o.official_identifier, o.first_observed_at, o.published_at, o.source_url, v.payload"
        " FROM observation o"
        " JOIN observation_version v ON v.version_id = o.latest_version_id"
        " WHERE o.source = 'openfda_recall' AND o.first_observed_at >= ?"
    )
    params: list[Any] = [back]
    if end_exclusive:
        sql += " AND o.first_observed_at < ?"
        params.append(end_exclusive)
    sql += " ORDER BY o.first_observed_at DESC"
    out: list[tuple[str, str, dict[str, Any]]] = []
    _seen_recalls: set[str] = set()
    try:
        conn = _sqlite3.connect(f"file:{store}?mode=ro", uri=True)
        try:
            rows = conn.execute(sql, tuple(params)).fetchall()
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 - a lane that cannot read its store reports nothing, never a guess
        return []
    for oid, seen_at, published_at, url, payload in rows:
        try:
            data = json.loads(payload) if isinstance(payload, str) else (payload or {})
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(data, dict):
            continue
        # P0 2026-12-29: dedupe by the recall number, not by the firm. Two recalls from one firm are two events.
        recall_no = str(data.get("product_res_number") or oid or "").strip().upper()
        if recall_no and recall_no in _seen_recalls:
            continue
        # `product_description` is a multi-line serialisation — 「GENERAL PACK;\nModel/Catalog Number: …」.
        # The first line is the product; the rest is model codes, which the page does not need to identify it.
        product = str(data.get("product_description") or "").split("\n")[0].strip().rstrip(";").strip()
        if not product:
            continue
        if recall_no:
            _seen_recalls.add(recall_no)
        firm = str(data.get("recalling_firm") or "").strip()
        full_reason = str(data.get("reason_for_recall") or "").strip()
        reason = full_reason
        # Keep the reader-facing string short: FDA's reason text runs to several hundred characters.
        if len(reason) > 90:
            reason = reason[:90].rstrip() + "…"
        posted = str(data.get("event_date_posted") or "").strip()[:10]
        initiated = str(data.get("event_date_initiated") or "").strip()[:10]
        cfres_id = str(data.get("cfres_id") or "").strip()
        # #926: the stored source_url can be the event-level listing (id=res_event_number).
        # FDA's product detail is cfres_id; use it when the payload carries it.
        detail_url = (
            f"https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRes/res.cfm?id={cfres_id}"
            if cfres_id else str(url or ""))
        dates = []
        if initiated:
            dates.append(f"厂商发起：{initiated}")
        if reason:
            dates.append(f"召回原因：{reason}")
        title = f"FDA 召回：{product}"[:300]
        if firm:
            title = f"FDA 召回：{firm} — {product}"[:300]
        out.append((posted, str(seen_at or ""), {
            "kind": "regulatory",
            "source": "FDA 召回",
            "url": detail_url,
            "title": title,
            "company": firm,
            "summary": "；".join(dates),
            # Use the FDA posting date, not when our scheduler first saw the row (#926).
            "published_raw": (posted or str(published_at or seen_at or "")[:10]),
            "identifier": f"recall:{oid or title}",
            "product_code": str(data.get("product_code") or ""),
            # CUA-012: keep the official source facts available to the editorial input and grounding guard.
            "source_reason_for_recall": full_reason,
            "source_action": str(data.get("action") or "").strip(),
            "source_root_cause_description": str(data.get("root_cause_description") or "").strip(),
            "source_product_quantity": str(data.get("product_quantity") or "").strip(),
            "source_product_description": str(data.get("product_description") or "").strip(),
        }))
    out.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [item for _, _, item in out][:RECALL_SURFACE]


def source_openfda_maude(since: str, until: str | None = None) -> list[dict[str, Any]]:
    """FDA MAUDE 器械不良事件 (adverse events) read from the radar's own observation store.

    PHASE II (2026-12-23): the brief had no adverse-event lane at all — the my-radar 「不良事件信号」
    filter could only ever answer 0 on a 2026-12-22 brief, while radar.db held 34,851 openfda_maude
    observations. This lane surfaces recent MDR reports grouped by manufacturer + brand (one row per
    product family per day, not one row per report), with the FDA source link and the report counts by
    event type. It reads the stored payload (date_received, event_type, product_problems) instead of
    re-fetching, the same way the recall lane does.
    """
    import sqlite3 as _sqlite3

    root = Path(os.environ.get("MEDRADAR_RADAR_DIR", "") or (ROOT / "data" / "radar"))
    store = root / "radar.db"
    if not store.is_file():
        return []
    try:
        start = (dt.date.fromisoformat(since) - dt.timedelta(days=MAUDE_LOOKBACK_DAYS)).strftime("%Y%m%d")
        end = (dt.date.fromisoformat(until or since) + dt.timedelta(days=1)).strftime("%Y%m%d")
    except ValueError:
        start, end = "", ""
    sql = (
        "SELECT v.payload FROM observation o"
        " JOIN observation_version v ON v.version_id = o.latest_version_id"
        " WHERE o.source = 'openfda_maude'"
    )
    params: list[Any] = []
    if start and end:
        sql += (" AND json_extract(v.payload, '$.date_received') >= ?"
                " AND json_extract(v.payload, '$.date_received') < ?")
        params.extend([start, end])
    sql += " LIMIT ?"
    params.append(MAUDE_SCAN_LIMIT)
    try:
        conn = _sqlite3.connect(f"file:{store}?mode=ro", uri=True)
        try:
            rows = conn.execute(sql, tuple(params)).fetchall()
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 - a lane that cannot read its store reports nothing, never a guess
        return []
    groups: dict[tuple[str, str], dict[str, Any]] = {}
    for (payload,) in rows:
        try:
            data = json.loads(payload) if isinstance(payload, str) else (payload or {})
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(data, dict):
            continue
        manufacturer = str(data.get("manufacturer") or "").strip()
        brand = str(data.get("brand_name") or "").strip()
        if not (manufacturer or brand):
            continue
        key = (manufacturer.upper(), brand.upper())
        g = groups.setdefault(key, {"manufacturer": manufacturer, "brand": brand, "count": 0,
                                    "events": {}, "problems": {}, "latest": "", "mdr_key": ""})
        g["count"] += 1
        et = str(data.get("event_type") or "Other").strip() or "Other"
        g["events"][et] = g["events"].get(et, 0) + 1
        for problem in data.get("product_problems") or []:
            problem = str(problem or "").strip()
            if problem:
                g["problems"][problem] = g["problems"].get(problem, 0) + 1
        recv = str(data.get("date_received") or "")
        if recv > g["latest"]:
            g["latest"] = recv
            g["mdr_key"] = str(data.get("mdr_report_key") or "")
    ranked = sorted(groups.values(), key=lambda g: (-g["count"], g["latest"]))[:MAUDE_SURFACE]
    out: list[dict[str, Any]] = []
    for g in ranked:
        ev = "、".join(f"{k} {v}" for k, v in sorted(g["events"].items(), key=lambda kv: -kv[1]))
        prob = "、".join(k for k, _ in sorted(g["problems"].items(), key=lambda kv: -kv[1])[:3])
        recv = g["latest"]
        published = f"{recv[:4]}-{recv[4:6]}-{recv[6:8]}" if len(recv) == 8 else ""
        label = (f"{g['manufacturer']} — {g['brand']}" if g["brand"] and g["manufacturer"]
                 else (g["brand"] or g["manufacturer"]))
        title = f"MAUDE 不良事件：{label} 报告 {g['count']} 例（{ev}）"[:300]
        detail = ("https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?mdrfoi__id=" + g["mdr_key"]
                  if g["mdr_key"] else "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/search.cfm")
        recv_text = f"（数据更新至 {published}）" if published else ""
        summary = f"FDA MAUDE{recv_text}收到 {g['count']} 份报告（{ev}）"
        if prob:
            summary += f"；主要产品问题：{prob}"
        out.append({
            "kind": "adverse_event",
            "source": "FDA MAUDE 不良事件",
            "url": detail,
            "title": title,
            "company": g["manufacturer"],
            "summary": summary[:300],
            "published_raw": published,
            "identifier": f"maude:{g['manufacturer'].upper()}:{g['brand'].upper()}",
            "product_code": "",
        })
    return out


def source_cninfo(since: str, until: str | None = None) -> list[dict[str, Any]]:
    """中国 NMPA 注册动态, read from the radar's cninfo lane.

    Round 584. **The brief had one Chinese lane and it was Hong Kong filings, not mainland registrations.**

    `/`'s own 编辑说明 says it 「看不见…中国大陆的监管数据库」. That is true of `www.nmpa.gov.cn`, which answers 412 to
    automated requests. It is not true of the A-share disclosure channel: `cninfo_announcements` held **62
    announcements in seven days**, and the great majority read 「取得医疗器械注册证」 — a device reaching the market in
    China, which is the mainland counterpart of a 510(k) clearance and, for a development director, the reason to
    open the brief at all.

    The lane also carries noise: 「法律意见书」, 「募投项目结项」, 「股东会」. Measured on the same 62: roughly 5 were
    paperwork about a shareholder meeting or a fund-raising account, and they say nothing about a device. So the
    filter is two-sided rather than a keyword hit — a device word must be present **and** a paperwork word must not.

    Read from the store, not re-fetched: the scan writer already mined these rows and the payload carries what the
    announcement said. `kind` is `approval` because an NMPA registration certificate is an authorisation to market,
    not a substantial-equivalence finding.
    """
    import sqlite3 as _sqlite3

    root = Path(os.environ.get("MEDRADAR_RADAR_DIR", "") or (ROOT / "data" / "radar"))
    store = root / "radar.db"
    if not store.is_file():
        return []
    try:
        back = (dt.date.fromisoformat(since) - dt.timedelta(days=CNINFO_LOOKBACK_DAYS)).isoformat()
    except ValueError:
        back = since
    try:
        end_exclusive = (dt.date.fromisoformat(until or since) + dt.timedelta(days=1)).isoformat()
    except ValueError:
        end_exclusive = ""
    sql = (
        "SELECT o.official_identifier, o.first_observed_at, o.published_at, o.source_url, o.title"
        " FROM observation o"
        " WHERE o.source = 'cninfo_announcements' AND o.first_observed_at >= ?"
    )
    params: list[Any] = [back]
    if end_exclusive:
        sql += " AND o.first_observed_at < ?"
        params.append(end_exclusive)
    sql += " ORDER BY o.first_observed_at DESC LIMIT ?"
    params.append(CNINFO_SURFACE * 6)
    try:
        conn = _sqlite3.connect(f"file:{store}?mode=ro", uri=True)
        try:
            rows = conn.execute(sql, tuple(params)).fetchall()
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        return []
    out: list[dict[str, Any]] = []
    for ident, seen_at, published_at, url, title in rows:
        text = str(title or "")
        if not text:
            continue
        # Noise first: a document about a shareholder meeting that also mentions 医疗器械 is still a document about
        # a shareholder meeting.
        if any(word in text for word in _CNINFO_PAPERWORK):
            continue
        if not any(word in text for word in _CNINFO_DEVICE):
            continue
        if len(out) >= CNINFO_SURFACE:
            break
        out.append({
            "kind": "approval",
            "source": "巨潮资讯（中国）",
            "url": str(url or ""),
            "title": text[:300],
            "company": text.split("：", 1)[0][:40] if "：" in text else "",
            "published_raw": str(published_at or seen_at or "")[:10],
            "identifier": f"cninfo:{ident or text}",
        })
    return out


#: Words that mean the announcement is about a device reaching a market. Matched against the headline, which in
#: cninfo carries the whole subject (`山外山（688410）：关于…取得医疗器械注册证的公告`).
_CNINFO_DEVICE = ("医疗器械", "注册证", "注册证书", "经营许可证", "经营备案凭证",
                  "三类证", "二类证")
#: Words that mean it is paperwork regardless of what it mentions.
_CNINFO_PAPERWORK = ("法律意见书", "募投", "股东会", "核查意见", "保荐", "独立董事", "监事会", "询价", "路演",
                      "信会师", "审计", "审阅", "会计师", "年度报告", "半年度报告", "年报", "业绩",
                      "问询", "质押", "担保", "减持", "增持", "回购", "章程", "董事会", "股东大会")


def source_health_canada(since: str, until: str | None = None) -> list[dict[str, Any]]:
    """加拿大卫生部器械召回, via the radar's own collector."""
    from medradar.intelligence.events import health_canada as _hc

    try:
        span = (dt.date.fromisoformat(until or since) - dt.date.fromisoformat(since)).days
    except ValueError:
        span = 0
    days = max(HEALTH_CANADA_LOOKBACK_DAYS, span + 1)
    end = until or since
    root = Path(os.environ.get("MEDRADAR_RADAR_DIR", "") or "/srv/medradar/data/radar")
    cache = root / "cache" / "health_canada.json"
    events = _hc.collect(days=days, today=_reference_datetime(end), cache_path=cache)
    return _bounded_daily_items(_regulator_items(events, label="加拿大卫生部", prefix="hc"), end)


def _bounded_daily_items(items: list[dict[str, Any]], end: str) -> list[dict[str, Any]]:
    """Keep regulator rows published on or before the brief date (backfill truth)."""
    return [item for item in items
            if not item.get("published_raw") or str(item.get("published_raw"))[:10] <= end]


def _reference_datetime(day: str) -> dt.datetime | None:
    """End-of-day UTC anchor for a historical brief's regulator lookback window."""
    try:
        return dt.datetime.fromisoformat(str(day) + "T23:59:59+00:00")
    except (TypeError, ValueError):
        return None


def source_fda_alerts(since: str, until: str | None = None) -> list[dict[str, Any]]:
    """FDA 早期警示：读已入库的 fda_device_alerts 观测，补上日报缺失的安全信号。"""
    import sqlite3 as _sqlite3

    root = Path(os.environ.get("MEDRADAR_RADAR_DIR", "") or (ROOT / "data" / "radar"))
    store = root / "radar.db"
    if not store.is_file():
        return []
    try:
        back = (dt.date.fromisoformat(since) - dt.timedelta(days=RECALL_LOOKBACK_DAYS)).isoformat()
    except ValueError:
        back = since
    try:
        end_exclusive = (dt.date.fromisoformat(until or since) + dt.timedelta(days=1)).isoformat()
    except ValueError:
        end_exclusive = ""
    sql = (
        "SELECT o.official_identifier, o.source_url, o.published_at, o.first_observed_at, v.payload"
        " FROM observation o"
        " JOIN observation_version v ON v.version_id = o.latest_version_id"
        " WHERE o.source = 'fda_device_alerts' AND o.first_observed_at >= ?"
    )
    params: list[Any] = [back]
    if end_exclusive:
        sql += " AND o.first_observed_at < ?"
        params.append(end_exclusive)
    sql += " ORDER BY o.first_observed_at DESC LIMIT ?"
    params.append(200)
    try:
        conn = _sqlite3.connect(f"file:{store}?mode=ro", uri=True)
        try:
            rows = conn.execute(sql, tuple(params)).fetchall()
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 - lane with no readable store reports nothing, never a guess
        return []
    out: list[dict[str, Any]] = []
    for oid, url, published, seen_at, payload in rows:
        try:
            data = json.loads(payload) if isinstance(payload, str) else (payload or {})
        except Exception:  # noqa: BLE001
            continue
        raw_editions = data.get("editions") if isinstance(data, dict) else []
        editions = raw_editions if isinstance(raw_editions, list) else []
        edition = editions[0] if editions and isinstance(editions[0], dict) else {}
        if str(edition.get("kind") or "") != "早期警示":
            continue
        product = str(edition.get("product") or "").strip()
        if not product or not url:
            continue
        out.append({
            "kind": "regulatory", "source": "FDA 早期警示", "url": str(url),
            "title": f"FDA 早期警示：{product}"[:300], "company": "",
            "summary": str(edition.get("area") or ""),
            "published_raw": str(published or seen_at or "")[:10],
            "identifier": f"fda-alert:{oid or url}",
            "accession": str(oid or ""),
        })
    return out


SOURCES = {
    "news": source_medtech_dive,
    "hkex": source_hkex,
    "filing": source_sec_8k,
    "clearance": source_openfda_510k,
    "trial": source_clinicaltrials,
    # Round 572: the two non-American regulators the radar was already collecting and the brief never showed.
    "mhra": source_mhra,
    "health_canada": source_health_canada,
    # Round 573: the event, not just the lifetime count the archive block already shows.
    "recall": source_openfda_recall,
    # Round 584: mainland China's NMPA registrations, via the A-share disclosure channel.
    "cninfo": source_cninfo,
    # 2026-12-17 (#1115): FDA Early Alerts were on the home page but never reached the brief.
    "fda_alerts": source_fda_alerts,
    # PHASE II (2026-12-23): FDA MAUDE adverse-event lane — my-radar 不良事件筛选此前恒为 0 的根因。
    "maude": source_openfda_maude,
}


# ------------------------------------------------------------------------------------------------------------- linking


#: Legal-form suffixes the register keeps and a headline drops. Measured 2026-12-06: the register holds
#: `BOSTON SCIENTIFIC CORPORATION` (DUNS 021717889) and the brief carried 「Boston Scientific wins FDA approval for IVL
#: catheter」 - `link_entity` returned `("", "")`, so the largest device company in the day's news printed with
#: 「关联档案: 无」 while `ABBOTT` matched and carried its reading.
_CORPORATE_SUFFIXES: tuple[str, ...] = (
    " CORPORATION", " CORPORATION.", " CORP", " CORP.", " INCORPORATED", " INC", " INC.",
    " LLC", " L.L.C.", " LTD", " LTD.", " LIMITED", " CO", " CO.", " COMPANY",
    " HOLDINGS", " GROUP", " GMBH", " AG", " S.A.", " SA", " PLC", " N.V.", " NV",
)


def _base_name(name: str) -> str:
    """The name with one legal-form suffix removed, or the name unchanged."""
    for suffix in _CORPORATE_SUFFIXES:
        if name.endswith(suffix) and len(name) - len(suffix) >= 6:
            return name[:-len(suffix)].strip().rstrip(",;:")
    return name


def register_names(db: Path) -> dict[str, str]:
    """Company name -> DUNS, from the register the rest of the site reads. Empty when the store is absent.

    Two keys per company where a suffix applies: the name as registered, and the name with the legal form removed.
    The short form is added **only when it is unambiguous** - 「ABBOTT」 and 「ABBOTT LABORATORIES」 are different
    rows and collapsing them would attach one company's device count to another's headline. Where two register
    rows share a short form, the short form is dropped and only the full names match.
    """
    try:
        import sqlite3

        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = conn.execute(
            "SELECT company_name, labeler_duns FROM udi_company WHERE device_count > 0").fetchall()
        conn.close()
    except Exception:  # noqa: BLE001 - no store means no linking, and the page says so
        return {}

    full: dict[str, str] = {}
    for name, duns in rows:
        if not name:
            continue
        full.setdefault(str(name).strip().upper(), str(duns))

    # Candidate short forms, and the full names that would produce each.
    short_to_full: dict[str, set[str]] = {}
    for name in full:
        short = _base_name(name)
        if short and short != name:
            short_to_full.setdefault(short, set()).add(name)

    names = dict(full)
    for short, owners in short_to_full.items():
        if short in names:
            continue                                   # the register already has this exact name; keep it
        if len(owners) == 1:
            names[short] = full[next(iter(owners))]
    return names


def _spans(text: str, needle: str) -> bool:
    """Is `needle` in `text` on word boundaries?

    Round 379. A plain substring test matched `MEDICA` - a real register row - inside 「Mako Medical」, so a Labcorp
    acquisition would have carried another company's device count. Two legal names that differ only by a suffix share
    a prefix (`ABBOTT` / `ABBOTT LABORATORIES`), and a substring test cannot tell a name from a fragment of one. Word
    boundaries can: a match must not be preceded or followed by a letter or digit.
    """
    start = text.find(needle)
    while start != -1:
        before = text[start - 1] if start else " "
        after_at = start + len(needle)
        after = text[after_at] if after_at < len(text) else " "
        if not before.isalnum() and not after.isalnum():
            return True
        start = text.find(needle, start + 1)
    return False


def _filing_read(company: str, link: str) -> dict[str, str]:
    """What the filing itself says: `{"title": ..., "summary": ...}`.

    Round 461c. **The title and the summary must come from the same reading.** The first version replaced only the
    title, and the model - judging a title against a template summary - wrote 「未披露发行规模与资金用途」 about a
    filing whose body states ,000,000, so the row was still folded as hollow.
    """
    generic = {"title": f"{company} 提交 8-K（重大事项）",
               "summary": f"申报公司名在注册表里匹配到「{company}」。8-K 本身只说明公司报告了重大事项，"
                          "具体内容要看原文——本页不代替你读它。"}
    try:
        import sys as _sys
        from pathlib import Path as _Path

        _here = str(_Path(__file__).resolve().parent)
        if _here not in _sys.path:
            _sys.path.insert(0, _here)
        import filing_text
        import json as _json

        folder = link.rsplit("/", 1)[0]
        listing = filing_text.fetch(folder + "/index.json")
        directory = (_json.loads(listing).get("directory") or {}).get("item") or []
        candidates = [str(one.get("name") or "") for one in directory
                      if str(one.get("name") or "").endswith(".htm")]
        if not candidates:
            return generic
        document = folder + "/" + candidates[0]
        body = filing_text.text_of(filing_text.fetch(document))
        readings = filing_text.operations_of_8k(body)
        if not readings:
            # Round 505. **The filing had content and we printed 「重大事项」.**
            #
            # Measured 2026-12-09 on INSULET CORP's 8-K. `index.json` lists
            # `exhibit991-boardappointmen.htm`, whose first line is
            # 「Insulet Appoints Tara Bunch and Patrick Spence to its Board of Directors」 — a governance change a
            # industry reader acts on. `operations_of_8k` looks for Item headings, and this body is an exhibit, so it
            # returned nothing and the row fell back to the hollow sentence.
            #
            # The exhibit's own first sentence is content. It is not a summary we wrote and not a guess: it is the text
            # the company filed. Bounded to the first 160 characters of it.
            lead = " ".join(body.split())[:400]
            # Strip the SEC SGML wrapper the exhibit body carries: `EX-99.1 2 exhibit991-boardappointmen.htm EX-99.1
            # Document Exhibit 99.1` is filing machinery, not the company's sentence. Measured 2026-12-09 - without
            # this the title read 「INSULET CORP 提交 8-K：EX-99.1 2 exhibit991-boardappointmen.htm EX-99.1 Document Ex」.
            import re as _re0

            lead = _re0.sub(r"^(?:\s*(?:EX-\d+\.\d+|EXHIBIT\s*\d+\.\d+|EX-\d+|\d+|[A-Za-z0-9_.-]+\.htm"
                            r"|Document|Exhibit\s*\d+\.\d+|EX-\d+\.\d+\s+\d+))+\s*", "", lead, flags=_re0.I)
            # Round 505b. **Mechanical text is not content, and printing it is worse than saying 「重大事项」.**
            #
            # Measured 2026-12-09 right after 505: of the day's three filings, INSULET read
            # 「Insulet Appoints Tara Bunch and Patrick Spence to its Board of Directors」 and the other two read
            # 「BIO-RAD LABORATORIES, INC. 提交 8-K：bio-20261208 0000012208 false 0000012208 2」 — XBRL instance data.
            # A reader would take that for our summary of the filing.
            #
            # So the candidate must look like prose before it is used: XBRL markers disqualify it, and so does a
            # lead that is mostly digits, punctuation or single tokens.
            _mech = ("us-gaap:", "xbrli:", "false", "true", "iso4217", "dei:", "0000")
            low = lead.lower()
            letters = sum(1 for ch in lead if ch.isalpha())
            words = [w for w in lead.split() if sum(1 for c in w if c.isalpha()) >= 2]
            if any(mark in low for mark in _mech) or letters < 30 or len(words) < 6:
                return generic
            # Round 535. **A press release's first line is who to call, not what happened.**
            #
            # Measured 2026-12-09 on VERU INC.'s 8-K: the row read 「Veru提交8-K，含投资者联系人与业绩」, because the
            # exhibit's opening sentence is 「Investor and Media Contact: Samuel Fisch Executive Director…」.
            # A contact block is filing furniture — the same class as the SEC SGML wrapper stripped in 505 — and a
            # reader learns nothing from it. Short sentences of that shape are skipped; the next one is used.
            _CONTACT = ("investor and media contact", "investor contact", "media contact", "for immediate release",
                        "forward-looking statements", "about ", "contacts:", "investor relations",
                        "this press release", "safe harbor")
            # Round 535b. **Skipping the contact block landed on the dateline.**
            #
            # Measured straight after 535: VERU's title became
            # 「ET – MIAMI, FL – December 8, 2026 – Veru Inc」 — the wire dateline, which is the same kind of furniture as
            # the contact block and tells a reader even less. A dateline is a place followed by a date followed by a
            # dash; that shape is what gets skipped, not the words around it.
            import re as _re2

            _DATELINE = _re2.compile(r"(^|–\s*)[A-Z][A-Za-z .]{2,24},\s*[A-Z]{2}\s*[–-]\s*[A-Z][a-z]+\s+\d{1,2},\s*\d{4}")
            for sentence in [one.strip() for one in body.split(". ") if one.strip()][:6]:
                if any(mark in sentence.lower()[:120] for mark in _CONTACT):
                    continue
                if _DATELINE.search(sentence[:120]):
                    continue
                lead = sentence[:400]
                break
            for stop in ("。", ". "):
                if stop in lead:
                    lead = lead.split(stop)[0] + ("。" if stop == "。" else ".")
                    break
            lead = lead.strip()
            if len(lead) >= 40:
                return {"title": f"{company} 提交 8-K：{lead[:60]}", "summary": lead[:160]}
            return generic
        import re as _re

        head = readings[0]
        field = head.split("（", 1)[0]
        # Round 462. The figures a reader acts on, pulled forward so the 220-character payload window cannot hide them.
        amounts: list[str] = []
        for one in readings:
            for found in _re.findall(r"[¥\$]\s?[\d,.]+\s*(?:million|billion|亿|万)?", one):
                value = found.strip()
                # Round 462d. **A par value is not a deal size.** Measured: the summary led with \.01
                # (「par value \.01 per share」) ahead of the \,000,000 the row is about. Under a hundred thousand
                # is a share price, a fee or a threshold, not an amount a reader acts on.
                digits = _re.sub(r"[^0-9.]", "", value.split("million")[0].split("billion")[0]) or "0"
                try:
                    magnitude = float(digits)
                except ValueError:
                    magnitude = 0.0
                if "million" in value:
                    magnitude *= 1_000_000
                elif "billion" in value:
                    magnitude *= 1_000_000_000
                if magnitude < 100_000:
                    continue
                if value and value not in amounts:
                    amounts.append(value)
        body = head.split("：", 1)[1] if "：" in head else ""
        return {"title": f"{company} {field}：{body}"[:180],
                # Round 462. **The figure has to be inside the first 220 characters, because that is all the
                # model is shown.** Measured: _filing_read put the whole sentence in summary, the payload builder
                # truncates to [:220], and Microbot's 「up to \,000,000」 sat past character 200 - so the model
                # wrote 「未披露可募金额上限与资金用途」 about a filing that states it, and the row stayed hollow.
                #
                # So the amounts lead. ody follows for context and is cut to what remains.
                "summary": (("读自 8-K 原文：" + ("、".join(amounts) + "。" if amounts else "") + body))[:300]}
    except Exception:  # noqa: BLE001 - an unreadable filing keeps the honest generic pair
        return generic


def _filing_title(company: str, link: str) -> str:
    """What the filing actually says, read from its body - or the honest generic title when the body cannot be read.

    Round 461. Round 460 built `tools/filing_text.py` and measured a real 8-K: the brief's row said
    「Microbot Medical Inc. 提交 8-K（重大事项）」 while the body's Item 1.01 said 「entered into an At Market Issuance
    Sales Agreement … up to $30,000,000」. The page then folded these rows into a paragraph admitting
    「SEC 的提要里没有正文，所以这些条目没有可判断的内容」 - true of the index, false of the filing.

    So the body is fetched here, once per filing. Three fetches a run, 46 KB to 2 MB each, 30 s each; a failure keeps
    the generic title rather than inventing one.
    """
    try:
        import sys as _sys
        from pathlib import Path as _Path

        # The collector may be run from any directory; iling_text sits beside it.
        _here = str(_Path(__file__).resolve().parent)
        if _here not in _sys.path:
            _sys.path.insert(0, _here)
        import filing_text

        # Round 461b. **The directory, not the document stem.** The index URL is
        # `.../<accession>/<accession>-index.htm`, so stripping `-index.htm` leaves `.../<accession>/<accession>` and
        # appending `/index.json` produced a 404 - measured on all three of the day's filings, each of which then fell
        # back to the generic title and looked like a parser failure rather than a URL mistake.
        folder = link.rsplit("/", 1)[0]
        listing = filing_text.fetch(folder + "/index.json")
        import json as _json

        directory = (_json.loads(listing).get("directory") or {}).get("item") or []
        candidates = [str(one.get("name") or "") for one in directory
                      if str(one.get("name") or "").endswith(".htm")]
        if not candidates:
            return f"{company} 提交 8-K（重大事项）"
        document = folder + "/" + candidates[0]
        readings = filing_text.operations_of_8k(filing_text.text_of(filing_text.fetch(document)))
        if not readings:
            return f"{company} 提交 8-K（重大事项）"
        # The form's own Item number, spoken as the event rather than as the form field.
        head = readings[0]
        field = head.split("（", 1)[0]
        body = head.split("：", 1)[1] if "：" in head else ""
        return f"{company} {field}：{body}"[:180]
    except Exception:  # noqa: BLE001 - an unreadable filing keeps the honest generic title
        return f"{company} 提交 8-K（重大事项）"


def link_entity(text: str, names: dict[str, str]) -> tuple[str, str]:
    """The longest register name appearing in the text on a word boundary, and its DUNS.

    Longest wins so `MEDTRONIC SOFAMOR DANEK` is not shadowed by `MEDTRONIC`, and boundaries keep a name from being
    found inside a longer unrelated word.

    Round 520. **A category word is not a company name, and matching one attaches another firm's readings.**

    Measured 2026-12-09 on the live front page. Moleculin Biotech's 8-K carried an 「关联档案」 block reading
    「注册表里名叫 BIOTECH INCORPORATED 的那个法人有 17 台器械 · 1 个产品码」. The filing is Moleculin's; the devices
    are **BIOTECH INCORPORATED's** — a different registrant whose name happens to be the second word of Moleculin's.
    `entity_name` was `BIOTECH`, a seven-character substring of the title that passes the boundary test.

    A reader cannot tell that apart from a correct link, and it is the worst kind of error this product can make: a
    true fact about the wrong company, printed next to a true fact about the right one.

    So a candidate must contain at least one token that is not a generic industry word. `MEDTRONIC`, `INSULET`,
    `BIOCARDIA` all do; `BIOTECH`, `MEDICAL`, `DEVICES`, `HEALTH` do not, and cannot stand alone as a match.
    """
    upper = (text or "").upper()
    best = ("", "")
    for name, duns in names.items():
        if len(name) < 6:
            continue
        if len(name) <= len(best[0]):
            continue
        if not _spans(upper, name):
            continue
        if not _distinctive(name):
            continue
        best = (name, duns)
    return best


#: Round 520. Words that describe what a company does, not which company it is. A register name made only of these
#: cannot be matched against prose, because it will find the wrong registrant — measured: `BIOTECH` inside
#: 「Moleculin Biotech, Inc.」 pointed at BIOTECH INCORPORATED's seventeen devices.
_GENERIC_NAME_WORDS = frozenset({
    "BIOTECH", "BIOSCIENCE", "BIOSCIENCES", "BIOLOGICS", "BIOPHARMA", "BIOPHARMACEUTICAL",
    "MEDICAL", "MEDICINE", "MEDICINES", "DEVICE", "DEVICES", "HEALTH", "HEALTHCARE", "HEALTHCARE",
    "SURGICAL", "SURGERY", "DIAGNOSTIC", "DIAGNOSTICS", "THERAPEUTIC", "THERAPEUTICS",
    "PHARMA", "PHARMACEUTICAL", "PHARMACEUTICALS", "LABS", "LAB", "LABORATORY", "LABORATORIES",
    "SYSTEM", "SYSTEMS", "TECHNOLOGY", "TECHNOLOGIES", "TECH", "INDUSTRIES", "INDUSTRIAL",
    "GROUP", "HOLDING", "HOLDINGS", "INTERNATIONAL", "GLOBAL", "AMERICA", "AMERICAN",
    "PRODUCTS", "SERVICES", "SOLUTIONS", "RESEARCH", "SCIENTIFIC", "INSTRUMENTS", "EQUIPMENT",
    "INC", "INCORPORATED", "CORP", "CORPORATION", "LTD", "LIMITED", "LLC", "CO", "COMPANY",
    "GMBH", "AG", "SA", "NV", "BV", "PLC", "PTY", "KK",
})


def _distinctive(name: str) -> bool:
    """True when at least one token of the register name identifies a company rather than an industry.

    Measured 2026-12-09: `BIOTECH INCORPORATED` and `Moleculin Biotech, Inc.` share the token `BIOTECH`, which is the
    whole of the first name and one word of the second. Only the second has `MOLECULIN`, so only that one may match.
    """
    tokens = [one for one in "".join(
        ch if (ch.isalnum() or ch.isspace()) else " " for ch in name.upper()).split() if one]
    return any(token not in _GENERIC_NAME_WORDS for token in tokens)


def product_code_context(db: Path, codes: Iterable[str]) -> dict[str, dict[str, str]]:
    """What FDA says a product code is: official device name, medical specialty, class, regulation.

    Round 532. **A clearance said which K number and which code, and nothing about the code.**

    Measured 2026-12-09 on the day's ten clearances: every row carried 「产品码 OLO」 inside `summary` and nothing else,
    because `product_code` was never promoted out of the summary string. A reader who does not already know that `OLO`
    is 「Orthopedic Stereotaxic Instrument · Neurology · Class 2 · 882.4560」 gets three letters and no meaning — and
    the class is the part an R&D director actually weighs, because a Class 3 clearance and a Class 2 one are different
    kinds of news.

    **Why this table and not a count.** Counting devices per code was measured at **1.6 s (491 rows) to 4.1 s (86,306
    rows)** for a `LIKE` scan — ten clearances would add 16–40 s to the 07:00 run. `product_code_class` is a direct
    lookup on the code and answered in **0.000–0.001 s** for all four codes tried. The class table is the cheap half of
    the same question, so it is the half that goes on the page.

    Returns `{}` for an unknown code and for an absent table; the caller then prints the code alone, which is what the
    page did before.
    """
    wanted = [str(one).strip().upper() for one in codes if str(one or "").strip()][:200]
    if not wanted or db is None:
        return {}
    try:
        import sqlite3 as _sqlite3

        conn = _sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            found: dict[str, dict[str, str]] = {}
            # One statement for the whole day's codes: a per-code round trip is ten connects and ten query plans.
            placeholders = ",".join("?" * len(wanted))
            rows = conn.execute(
                "SELECT product_code, device_name, medical_specialty, device_class, regulation_number"
                f" FROM product_code_class WHERE product_code IN ({placeholders})", wanted).fetchall()
            for code, name, specialty, klass, regulation in rows:
                found[str(code)] = {
                    "device_name": str(name or ""),
                    "medical_specialty": str(specialty or ""),
                    "device_class": str(klass or ""),
                    "regulation_number": str(regulation or ""),
                }
            return found
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 - an older store without the table still renders
        return {}


def entity_context(db: Path, duns: str, *, limit: int = 3) -> dict[str, Any]:
    """What the archive holds for one DUNS, read at generation time so the page never carries a stale count.

    Founder requirement 6: 将重要资讯关联现有企业、器械、专利和科研档案. A DUNS on its own is an identifier; this is
    the reading a reader can check the news against - how many devices the company has registered, how many product
    codes that spans, and the newest clearance on file with its K number and decision date.

    Returns empty fields with a stated `reason` when the store is absent or the DUNS is unknown, because 「we could
    not look」 and 「they have nothing」 are different facts.
    """
    out: dict[str, Any] = {"devices": 0, "codes": 0, "premarket_rows": 0, "premarket_max": "",
                           "reason": "", "name": "", "kindred_entities": 0, "kindred_devices": 0,
                           "trials": 0, "recalls": 0, "recalls_newest": ""}
    if not duns:
        out["reason"] = "没有 DUNS"
        return out
    problems: list[str] = []
    try:
        import sqlite3

        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            # Each read is isolated: one failing query must not zero the others. The first version of this function
            # put all four in one try, and `udi_premarket` has no `k_number` column - so the exception silently wiped
            # `kindred_entities` to 0 and the page printed 「最近清关 无」 where the truth was 「the query failed」.
            # That is the exact defect this project spent twenty rounds cataloguing, inside code written minutes
            # earlier. Measured 2026-12-06.
            try:
                row = conn.execute("SELECT company_name, device_count FROM udi_company WHERE labeler_duns = ?",
                                   (duns,)).fetchone()
                out["name"] = str((row or ["", ""])[0] or "")
                out["devices"] = int((row or ["", 0])[1] or 0)
            except Exception as error:  # noqa: BLE001
                problems.append(f"udi_company: {type(error).__name__}")
            try:
                code_rows = conn.execute(
                    "SELECT product_codes FROM udi_device WHERE labeler_duns = ? LIMIT 4000", (duns,)).fetchall()
                codes: set[str] = set()
                for (raw,) in code_rows:
                    try:
                        for one in json.loads(raw) if raw else []:
                            if one:
                                codes.add(str(one).strip())
                    except Exception:  # noqa: BLE001
                        continue
                out["codes"] = len(codes)
            except Exception as error:  # noqa: BLE001
                problems.append(f"udi_device: {type(error).__name__}")
            # `udi_premarket` carries only submission_number / supplement_number / device_key / labeler_duns - **no
            # decision date and no device name**, measured 2026-12-06. So this says how many premarket records the
            # entity has and which number is highest; it does **not** say "the most recent clearance", because the
            # table cannot support that claim.
            try:
                pm = conn.execute(
                    "SELECT COUNT(*), MAX(submission_number) FROM udi_premarket WHERE labeler_duns = ?",
                    (duns,)).fetchone()
                if pm:
                    out["premarket_rows"] = int(pm[0] or 0)
                    out["premarket_max"] = str(pm[1] or "")
            except Exception as error:  # noqa: BLE001
                problems.append(f"udi_premarket: {type(error).__name__}")
            # Round 443. Founder deliverable 「用户能将事件与已有研究证据关联」: the trials this company sponsors.
            #
            # 	rial.lead_sponsor is a name string, not a DUNS, so this matches on the register name - and it counts
            # **DISTINCT nct_id**, because 	rial holds several rows per trial (7,356 rows for... fewer distinct
            # ids) and COUNT(*) said 1083 for both Medtronic and Johnson & Johnson. That is the project rule 「行
            # 不是记录」, met here by accident and caught by comparing two companies whose row counts were identical.
            #
            # A name match is a **candidate** link, not an identity link: it will miss subsidiaries filed under
            # another name and it can match a partner. The page says 「名下登记」 and shows the sponsor string it
            # matched, so the reader can see the join for what it is.
            try:
                # **A one-word name is not a name.** Measured 2026-12-08: an 8-K row whose extracted entity was
                # SOLUTIONS (from 「Greenwave Technology Solutions」 and 「Iveda Solutions」, two unrelated non-medical
                # companies) matched **51** trials by LIKE '%SOLUTIONS%' - sponsors that have nothing to do with it.
                # Requiring two tokens turns 「SOLUTIONS」 into no claim at all and keeps 「MICROPORT ORTHOPEDICS」.
                words = str(out.get("name") or "").upper().split()
                if len(words) >= 2:
                    sponsor = "%".join(words[:2])
                    row = conn.execute(
                        "SELECT COUNT(DISTINCT nct_id) FROM trial WHERE UPPER(lead_sponsor) LIKE ?",
                        (f"%{sponsor}%",)).fetchone()
                    out["trials"] = int((row or [0])[0] or 0)
            except Exception as error:  # noqa: BLE001
                problems.append(f"trial: {type(error).__name__}")
            # **The scope of the device count.** Measured 2026-12-06: the register row literally named `ABBOTT` holds
            # 14 devices; seventeen rows starting with the same word hold 4,457 between them. A brief that prints 14
            # without naming its subject is wrong by a factor of 300.
            if out["name"]:
                try:
                    prefix = out["name"].split()[0]
                    kindred = conn.execute(
                        "SELECT COUNT(*), COALESCE(SUM(device_count), 0) FROM udi_company"
                        " WHERE UPPER(company_name) LIKE ? AND labeler_duns <> ?",
                        (prefix.upper() + "%", duns)).fetchone()
                    if kindred:
                        out["kindred_entities"] = int(kindred[0] or 0)
                        out["kindred_devices"] = int(kindred[1] or 0)
                except Exception as error:  # noqa: BLE001
                    problems.append(f"prefix: {type(error).__name__}")
        finally:
            conn.close()
    except Exception as error:  # noqa: BLE001 - a missing database is a reason, not a zero
        out["reason"] = f"{type(error).__name__}: {error}"[:80]
        return out
    if problems:
        out["reason"] = "；".join(problems)[:100]
    # Round 446. Founder deliverable 「用户能将事件与已有研究证据关联」, risk side: how often this firm has been the
    # **recalling party**. `device/recall` is on the same host as the 510(k) lane and holds 59,937 records.
    #
    # Measured 2026-12-08: MEDTRONIC **1,938** · ABBOTT **916**. That is a real signal for a development director -
    # the company buying a product line is also the company with a recall history.
    #
    # **The window is stated, not implied.** The count spans the whole database and its newest event is 2026-11-05,
    # so 「1,938 次」 alone would read as a recent figure - the same error as printing 14 devices when the prefix holds
    # 4,457. The page prints 全部历史 and the newest date. A failed call leaves the field at 0, which the page reads as
    # 「没查到」 rather than 「没有」.
    recalls = _recall_count(out.get("name") or "")
    if recalls:
        out.update(recalls)
    return out


#: Round 446. Words that are not a company by themselves. A one-token name is only rejected when it is one of these -
#: the first rule was 「two tokens or nothing」, which was measured to throw away **MEDTRONIC**, a perfectly specific
#: one-word company, while correctly rejecting **SOLUTIONS** (extracted from two unrelated non-medical 8-K filers).
_GENERIC_NAMES = frozenset({
    "SOLUTIONS", "SYSTEMS", "TECHNOLOGIES", "TECHNOLOGY", "MEDICAL", "HEALTH", "HEALTHCARE",
    "GROUP", "HOLDINGS", "INTERNATIONAL", "INDUSTRIES", "PRODUCTS", "SERVICES", "DEVICES",
    "LABORATORIES", "PHARMACEUTICALS", "SCIENCES", "COMPANY", "CORPORATION", "LIMITED",
})


def _name_is_specific(name: str) -> bool:
    """Is this name specific enough to match a sponsor or a recalling firm against?

    A two-word name always is. A one-word name is, unless the word is a category every other company also uses.
    """
    words = str(name or "").upper().split()
    if len(words) >= 2:
        return True
    return bool(words) and words[0] not in _GENERIC_NAMES and len(words[0]) >= 5


def _recall_count(name: str) -> dict[str, Any]:
    """How many FDA recall records name this firm as the recalling party, and the newest date.

    Name matching again, not a DUNS: `recalling_firm` is a free-text field. Returns `{}` when the name is too generic
    to be specific or the call fails, so the page prints nothing rather than a zero it cannot support.
    """
    if not _name_is_specific(name):
        return {}
    words = str(name).upper().split()
    firm = " ".join(words[:2]).title() if len(words) >= 2 else words[0].title()
    try:
        import urllib.parse

        # Round 446b. **`limit=1` returns the first record, not the newest.** Measured: without the sort,
        # `recalls_newest` for MEDTRONIC came back as **2011-01-20** while the database's newest event is 2026-11-05 -
        # a wrong date printed with the same confidence as a right one. The count is unaffected; the date needed the
        # sort.
        url = ("https://api.fda.gov/device/recall.json?limit=1&sort=event_date_initiated:desc&search="
               + urllib.parse.quote(f'recalling_firm:"{firm}"'))
        with urllib.request.urlopen(url, timeout=8) as response:
            body = json.loads(response.read().decode("utf-8", "replace"))
        meta = body.get("meta") or {}
        total = int(((meta.get("results") or {}) or {}).get("total") or 0)
        first = ((body.get("results") or [{}]) or [{}])[0] or {}
        return {"recalls": total, "recalls_newest": str(first.get("event_date_initiated") or "")}
    except Exception:  # noqa: BLE001 - a missing risk line is one sentence fewer, not a broken brief
        return {}


def attach_product_codes(items: list[dict[str, Any]], db: Path | None) -> int:
    """Give every clearance the FDA's own description of its product code. Returns how many got one.

    Round 532. `product_code` lived only inside the `summary` string — 「K 号 K262177 · 决定日 … · 产品码 OLO」 — and a
    reader who does not already know that `OLO` is 「Orthopedic Stereotaxic Instrument · Neurology · Class 2 ·
    882.4560」 was given three letters. The class is the part that decides how much a clearance matters, so it goes on
    the row.
    """
    if not db:
        # Round 532b. **Promotion does not need a database, and returning early hid that.** The first version bailed on
        # `if not db` before reading the code out of the summary, so a store-less run left `product_code` empty and the
        # test that asserts the promotion failed for the right reason. Reading the code is pure string work; only the
        # FDA lookup needs the store.
        db = None
    codes: list[str] = []
    for item in items:
        if str(item.get("kind") or "") != "clearance":
            continue
        # Round 532c. The field first; the summary regex is only the fallback for rows built before 532c, because the
        # model rewrites summary and takes the code with it.
        code = str(item.get("product_code") or "").strip()
        if not code:
            # The code is inside the summary the 510(k) builder wrote; read it from there rather than re-fetching.
            import re as _re

            found = _re.search(r"产品码\s*([A-Z0-9]{3})", str(item.get("summary") or ""))
            code = found.group(1) if found else ""
        if code:
            item["product_code"] = code
            codes.append(code)
    looked = product_code_context(db, codes) if db else {}
    attached = 0
    for item in items:
        code = str(item.get("product_code") or "")
        detail = looked.get(code)
        if not detail:
            continue
        item["product_code_context"] = detail
        attached += 1
    return attached


def attach_context(items: list[dict[str, Any]], db: Path | None) -> int:
    """Give every item that resolved to a register entity the archive's own reading. Returns how many got one."""
    if not db:
        return 0
    cache: dict[str, dict[str, Any]] = {}
    attached = 0
    for item in items:
        duns = str(item.get("entity_duns") or "")
        if not duns:
            continue
        if duns not in cache:
            cache[duns] = entity_context(db, duns)
        item["entity_context"] = cache[duns]
        if cache[duns].get("devices"):
            attached += 1
    return attached


# -------------------------------------------------------------------------------------------------------------- build


def normalise(items: Iterable[dict[str, Any]], names: dict[str, str]) -> list[dict[str, Any]]:
    """Add identity, entity link and a stable hash. Deduplicate by identity, keeping every source URL."""
    merged: dict[str, dict[str, Any]] = {}
    for item in items:
        item["title"] = _clean(str(item.get("title") or "")) or str(item.get("title") or "")
        if item.get("summary"):
            item["summary"] = _clean(str(item.get("summary") or ""))
        key = event_key(item)
        entity_name, duns = link_entity(f"{item.get('title','')} {item.get('company','')}", names)
        record = merged.get(key)
        if record is None:
            item["event_id"] = hashlib.sha256(key.encode()).hexdigest()[:16]
            item["entity_name"] = entity_name
            item["entity_duns"] = duns
            item["sources"] = [{"name": item["source"], "url": item["url"]}]
            item["also_reported_by"] = []
            merged[key] = item
            continue
        record["also_reported_by"].append(item["source"])
        # CUA-012: a duplicate row from another lane must not discard official recall facts.
        for _official_key in ("source_reason_for_recall", "source_action", "source_root_cause_description",
                              "source_product_quantity", "source_product_description"):
            if not record.get(_official_key) and item.get(_official_key):
                record[_official_key] = item[_official_key]
        if item["url"] not in [s["url"] for s in record["sources"]]:
            record["sources"].append({"name": item["source"], "url": item["url"]})
    return list(merged.values())


def rank(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Kind first (the founder's ranking rule), then how many sources carry it, then recency."""
    return sorted(items, key=lambda item: (
        KIND_ORDER.get(str(item.get("kind")), 9),
        -len(item.get("sources") or []),
        str(item.get("published_raw") or ""),
    ), reverse=False)


# --------------------------------------------------------------------------------------------- the model stage


def load_key(env_file: str = "/srv/medradar/.env") -> str:
    """The DeepSeek key, from the environment or the root-only file. Never logged, never written out."""
    from os import environ

    key = environ.get("DEEPSEEK_API_KEY", "").strip()
    if key:
        return key
    try:
        for line in Path(env_file).read_text(encoding="utf-8").splitlines():
            if line.startswith("DEEPSEEK_API_KEY="):
                return line.split("=", 1)[1].strip()
    except Exception:  # noqa: BLE001 - no key is a state, not a crash
        return ""
    return ""


def model_name(env_file: str = "/srv/medradar/.env") -> str:
    from os import environ

    value = environ.get("DEEPSEEK_MODEL", "").strip()
    if value:
        return value
    try:
        for line in Path(env_file).read_text(encoding="utf-8").splitlines():
            if line.startswith("DEEPSEEK_MODEL="):
                return line.split("=", 1)[1].strip()
    except Exception:  # noqa: BLE001
        pass
    return "deepseek-flash"


def _editorial_evidence(item: Mapping[str, Any]) -> str:
    """Source text the editorial model may rely on and the grounding guard accepts (CUA-012)."""
    parts = [str(item.get(k) or "") for k in ("title", "summary", "source")]
    for key in ("source_reason_for_recall", "source_action", "source_root_cause_description",
                "source_product_quantity", "source_product_description"):
        value = str(item.get(key) or "").strip()
        if value:
            parts.append(value)
    return " ".join(parts)


def _model_payload_item(index: int, item: Mapping[str, Any]) -> dict[str, Any]:
    """One compact model input row; official recall details are included when the collector stored them."""
    row: dict[str, Any] = {"i": index, "title": item.get("title", ""),
                           "summary": str(item.get("summary") or "")[:220],
                           "source": item.get("source", "")}
    for key, label, limit in (
        ("source_reason_for_recall", "official_reason_for_recall", 1600),
        ("source_action", "official_action_taken", 2200),
        ("source_root_cause_description", "official_root_cause", 200),
        ("source_product_quantity", "official_product_quantity", 40),
        ("source_product_description", "official_product_description", 900),
    ):
        text = " ".join(str(item.get(key) or "").split())
        if text:
            row[label] = text[:limit]
    return row


def enrich_with_llm(items: list[dict[str, Any]], *, key: str, model: str,
                    batch: int = 20, timeout: int = 90) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Classify and summarise in Chinese with DeepSeek, one batched request per 20 items.

    **What the model is asked to do, and what it is not.** It decides `kind`, writes a 25-word Chinese `summary`, and
    scores `importance` 1-5. It never sees a URL it could invent, and its answer is merged by index onto the record
    the collector already built - so a hallucinated title cannot replace a real one. `kind` is accepted only if it is
    one of the seven the page knows; anything else keeps the rule-based classification.

    Usage and failure are returned rather than assumed: the caller writes them into the brief, so a day where the
    model did not run says so on the page.
    """
    if not key or not items:
        return items, {"used": False, "reason": "没有可用的 DEEPSEEK_API_KEY" if not key else "没有条目"}
    allowed = set(KIND_ORDER)
    totals = {"prompt_tokens": 0, "completion_tokens": 0, "calls": 0}
    # Round 443b. **The record cannot be its own evidence, and one snapshot per call is not enough.**
    #
    # Measured 2026-12-08: `calls: 2` means two chunks, and an item that lands in both had `original_text` captured
    # on the SECOND pass - by then the model had written its own summary, so 「Merit」, which the model invented and
    # put in that summary, was found "in the source" and passed the grounding guard. The brief printed
    # `还不知道的：Merit交易金额与审批条件未披露` with `unknown_dropped: None`.
    #
    # One snapshot per item, taken before any chunk is sent.
    _pristine = {index: _editorial_evidence(row) for index, row in enumerate(items)}
    for start in range(0, len(items), batch):
        chunk = items[start:start + batch]
        payload = [_model_payload_item(start + offset, item) for offset, item in enumerate(chunk)]
        instruction = (
            "你是医疗器械行业情报编辑。对下面每一条，给出五个字段："
            "kind（只能是 merger / approval / clinical / regulatory / clearance / trial / adverse_event / other 之一）、"
            "summary（25 个汉字以内的中文摘要，只写这条自己说了什么，不要推测影响）、"
            # Round 575. **The scoring rule named two kinds and left the rest to chance.**
            #
            # The old text was one clause: 「并购与审批高于常规清关」. Measured 2026-12-09: the brief carried six FDA
            # recalls — an intra-aortic balloon pump whose inflation alarm can fail, a GLP centrifuge module, an
            # intraocular lens — and the model scored **3, 3, 3, 2, 2, 2**. The reason is in the instruction: it said
            # where mergers and approvals sit relative to routine clearances and said nothing about a device already
            # on the market being pulled. 「regulatory」 had no anchor, so the model treated it as neither.
            #
            # This is why round 574's fix was wrong in kind: demoting `clearance` in `KIND_ORDER` would have moved the
            # rows without asking who assigns the number. The number comes from here.
            #
            # The added clause gives an anchor with a boundary, not an instruction to inflate: the top band is for a
            # failure that can hurt a patient or stop therapy, the low band for a label or instruction correction.
            # That is FDA's own distinction between a device that may cause harm and one whose paperwork is wrong.
            "importance（1-5 的整数，5 最重要）。参照：并购与审批高于常规清关；"
            "召回、安全通告、停用令这类**已上市器械的风险**，按后果给分——"
            "标题写明失效可能伤害患者或中断治疗的给 4 或 5，只是标签或说明书更正的给 2 或 3，"
            "不因为是「监管」一类就压到低分、也不因为写了「召回」就一律给高分。"
            "why（40 个汉字以内，**这条为什么值得一类研发人员知道**。必须能指回标题或摘要里的字，"
            "不能引入标题没有的公司、数字或监管程序。这会被印成「分析判断」。）、"
            "unknown（30 个汉字以内，**要判断它的影响还缺什么**——例如「未披露交易金额」「未说明产品是否已在中国注册」。"
            "如果你从标题就能确定影响，写「」空串。这会被印成「还不知道的」。）。"
            "若条目附带 official_reason_for_recall / official_action_taken / official_root_cause / official_product_quantity / official_product_description，"
            "这些是已采集的官方原文事实：why 与 unknown 必须据此判断；不得把原文已经说明的失效机制、原因、措施或数量写成「未说明/未披露/未知」。"
            "unknown 只写这些原文确实尚未回答的影响边界（例如实际患者伤害报告数、是否已在中国注册）。"
            "不要编造标题和已给官方字段里没有的事实。只输出 JSON：{\"items\":[{\"i\":序号,\"kind\":\"…\","
            "\"summary\":\"…\",\"importance\":整数,\"why\":\"…\",\"unknown\":\"…\"}]}"
        )
        body = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": "You return strict JSON only. Never invent facts."},
                {"role": "user", "content": instruction + "\n\n" + json.dumps(payload, ensure_ascii=False)},
            ],
            "temperature": 0,
            # Round 432. **3000 was too small and the loss was silent.** Measured 2026-12-08: the daily run spent
            # `completion_tokens: 6000` across **two** calls — 3000 each, i.e. both hit the cap exactly — and not one
            # of the 35 items ended up with a model `summary`, `analysis` or `importance`. `summary_source` was 0,
            # `analysis` 0, `importance` 0, and `kind` had fallen back to `source_kind`. The brief still recorded
            # `model: {used: True}`, so it claimed the editorial layer had run.
            #
            # Each item's answer asks for a 25-character Chinese summary, a 40-character analysis and a 30-character
            # unknown, plus kind and score - well over 150 tokens of Chinese per item at 2-3 tokens per character.
            # A ten-item chunk therefore needs more than 3000 and gets truncated mid-JSON, which fails to parse and
            # used to vanish without a trace (see the `continue` below).
            "max_tokens": 8000,
            "response_format": {"type": "json_object"},
        }).encode()
        request = urllib.request.Request(
            "https://api.deepseek.com/chat/completions", data=body,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                     "User-Agent": UA})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                reply = json.loads(response.read().decode("utf-8", "replace"))
        except Exception as error:  # noqa: BLE001 - a failed call leaves the rules in place
            return items, {"used": False, "reason": f"{type(error).__name__}: {error}"[:100], **totals}
        usage = reply.get("usage") or {}
        totals["prompt_tokens"] += int(usage.get("prompt_tokens") or 0)
        totals["completion_tokens"] += int(usage.get("completion_tokens") or 0)
        totals["calls"] += 1
        try:
            content = json.loads(reply["choices"][0]["message"]["content"])
        except Exception as error:  # noqa: BLE001
            # Round 432. **This used to `continue` and leave nothing behind**, so a truncated or malformed answer
            # cost the whole chunk's editorial layer while `totals["used"]` still said True. Measured 2026-12-08:
            # 35 items, zero summaries from the model, zero analyses, zero scores, and `used: True` in the file.
            # A brief that says the model classified it must be able to prove it did.
            totals["parse_failed"] = int(totals.get("parse_failed") or 0) + 1
            totals["parse_error"] = f"{type(error).__name__}: {error}"[:120]
            continue
        for answer in content.get("items") or []:
            try:
                index = int(answer.get("i"))
            except (TypeError, ValueError):
                continue
            if not (0 <= index < len(items)):
                continue
            target = items[index]
            # Round 436b. **Capture what the source said before the model touches the record.**
            #
            # Measured 2026-12-08, first run of the guard: `dropped_ungrounded` was 1 and the merged item still read
            # `还不知道的: 未披露Merit交易金额与剥离业务收入`. The reason is an ordering bug - `source_text` was built
            # from `target["summary"]`, and the model's own summary (「波士顿科学拟剥离外周栓塞弹簧圈给Merit」) had
            # **already been written** by the time the check ran, so `Merit` was found "in the source" and passed.
            #
            # The record cannot be its own evidence. This snapshot is taken once, from the row as the collector built
            # it, and every grounding test compares against it.
            #
            # Round 443b: even that was not enough, because it was a snapshot **per call** - an item appearing in both
            # chunks got its second snapshot after the first chunk's model summary had already been written. Use the
            # one-per-item snapshot taken before any chunk was sent.
            original_text = _pristine.get(index) or _editorial_evidence(target)
            kind = str(answer.get("kind") or "").strip()
            if kind in allowed:
                target["kind"] = kind
                target["kind_source"] = "model"
            # Round 377. Founder rule 5: 每条判断标「分析判断」或「推断」，并给依据；不能证实的地方写进「还不知道的」.
            # The brief carried titles and a 25-character summary and **no judgement at all**. These two fields are
            # that judgement, kept in their own keys so the page can label them as such - a reader must be able to
            # tell a reported fact from the editor's inference without being told twice.
            why = str(answer.get("why") or "").strip()
            gap = str(answer.get("unknown") or "").strip()
            # Round 436. **The prompt says 「不能引入标题没有的公司、数字或监管程序」, and nothing checked.**
            #
            # Measured 2026-12-08 on the Boston Scientific merger, whose title is 「offloads peripheral embolization
            # coils ahead of Penumbra buy」:
            #
            #     分析判断: 为145亿美元收购剥离资产，反映反垄断前置条件
            #     还不知道的: 未披露Merit交易金额
            #
            # `145` appears nowhere in the title or the source summary, and `Merit` appears nowhere at all. Both were
            # printed under 「分析判断」 and 「还不知道的」 as though they were facts the source supports. A judgement
            # may synthesise - 「反映反垄断前置条件」 is a reading - but a **number** and a **company name** are
            # claims, and a claim the source does not contain is the one failure this desk cannot publish.
            #
            # So each field is checked against what the source actually says, and an ungrounded field is dropped
            # rather than printed. Dropping loses a sentence; printing it loses the reader's ability to trust the
            # other thirty-four.
            if why:
                bad = _ungrounded(why, original_text)
                if bad:
                    totals["dropped_ungrounded"] = int(totals.get("dropped_ungrounded") or 0) + 1
                    # Round 442. **Say that a judgement existed and why it is absent.**
                    #
                    # The guard was right to drop it - measured 2026-12-08, the day's most important row lost its
                    # 分析判断 because the model wrote 「为145亿美元收购」 and the title names no price. But a reader
                    # then saw a top story with no judgement and no reason, which is indistinguishable from the
                    # model having nothing to say. The founder's rule is 不能证实的地方写进「还不知道的」; a field
                    # withheld for that reason belongs in the same place as one that could not be filled.
                    target["analysis_dropped"] = ", ".join(bad)[:60]
                    why = ""
            if gap:
                bad = _ungrounded(gap, original_text)
                if bad:
                    totals["dropped_ungrounded"] = int(totals.get("dropped_ungrounded") or 0) + 1
                    target["unknown_dropped"] = ", ".join(bad)[:60]
                    gap = ""
                # Round 463. **A gap that contradicts the source is not a gap.** The four pipe fixes above all
                # moved the input and left the model saying 「未披露可募金额」 over `$30,000,000`; this is the check at
                # the exit. The reason is recorded in `unknown_dropped` so the page can say why the field is empty,
                # rather than printing nothing and looking as though the model had nothing to say.
                if gap and _contradicted_gap(gap, original_text):
                    totals["dropped_contradicted"] = int(totals.get("dropped_contradicted") or 0) + 1
                    target["unknown_dropped"] = "源里写着金额，模型仍说未披露"[:60]
                    gap = ""
                if gap and _contradicted_recall_gap(gap, target):
                    totals["dropped_contradicted_recall"] = int(totals.get("dropped_contradicted_recall") or 0) + 1
                    target["unknown_dropped"] = "官方召回原文已说明具体失效原因与措施，模型仍写成未知"[:60]
                    gap = ""
            if why:
                target["analysis"] = why[:80]
            if gap:
                target["unknown"] = gap[:60]
            summary = str(answer.get("summary") or "").strip()
            if summary:
                target["summary"] = summary[:200]
                target["summary_source"] = "model"
            try:
                target["importance"] = max(1, min(5, int(answer.get("importance"))))
            except (TypeError, ValueError):
                # Round 432. Counted, not swallowed: an item the model answered without a usable score is a
                # different thing from an item the model never saw, and the brief must be able to tell them apart.
                totals["scored_missing"] = int(totals.get("scored_missing") or 0) + 1
    # Round 432. `used` now means **the model's answer reached the brief**, not "we made an HTTP call". When every
    # call parsed but no item took a summary, that is the same loss as a parse failure and it must read as one.
    applied = sum(1 for item in items if item.get("summary_source") == "model")
    totals["applied"] = applied
    totals["used"] = applied > 0
    if not totals["used"]:
        totals["reason"] = ("model answered but nothing was applied"
                           if not totals.get("parse_failed") else "model answer did not parse")
    totals["model"] = model
    return items, totals


#: Round 463. Words that make a 「未披露」 claim *about money*. Only these are checked against the source, because
#: 「未披露是否已在中国注册」 is a real gap the source often cannot fill, and dropping it would lose information.
_MONEY_WORDS = ("金额", "规模", "价格", "对价", "美元", "亿", "万", "募资", "融资额", "交易额")
_MONEY_FIGURE = re.compile(r"[¥$]\s?[\d,.]+|[\d,.]+\s*(?:亿美元|万元|亿元|million|billion)")


def _contradicted_gap(gap: str, source_text: str) -> bool:
    """True when a gap claims money was not disclosed while the source states a figure.

    Round 463. **The output-side guard K-58 asked for.** Measured 2026-12-08 over four rounds of piping work: the
    collector read Microbot's 8-K body, led the summary with the thirty-million-dollar figure, and the model still
    wrote 「未披露可募资金额与资金用途」 - so the row stayed importance 2, was folded as hollow, and the reader never
    saw a filing that states its own number. Every pipe fix moved the input closer and the output did not move, which
    is the signal that the defect is the claim, not the wire.

    Scope is deliberately narrow: only a gap that talks about **money** is checked, and only against a **figure in
    the source**. 「未披露是否已在中国注册」 survives, because the source usually cannot answer it and dropping it
    would remove a real gap.
    """
    claim = str(gap or "")
    if not claim or not any(word in claim for word in _MONEY_WORDS):
        return False
    if "未披露" not in claim and "未说明" not in claim and "未知" not in claim:
        return False
    return bool(_MONEY_FIGURE.search(str(source_text or "")))


#: CUA-012: a gap denying a mechanism the official recall reason already explains is a wrong claim about
#: the source, not a genuine unknown. Scope stays narrow: only explicit mechanism/failure denial phrases,
#: only when a substantive official reason_for_recall was collected. Real unknowns (e.g. actual injury
#: report counts or registration status) survive.
_RECALL_MECHANISM_DENIALS = ("具体失效", "失效机制", "风险机制", "具体故障", "故障机制", "具体原因", "失效原因", "风险原因")
_GAP_ABSENCE_WORDS = ("未说明", "未披露", "未知", "不明", "没有说明", "未提及")


def _contradicted_recall_gap(gap: Any, item: Mapping[str, Any]) -> bool:
    claim = str(gap or "")
    reason = str(item.get("source_reason_for_recall") or "").strip()
    if len(reason) < 40:
        return False
    if not any(term in claim for term in _RECALL_MECHANISM_DENIALS):
        return False
    return any(word in claim for word in _GAP_ABSENCE_WORDS)


def _ungrounded(claim: str, source_text: str) -> list[str]:
    """Which facts in `claim` the source does not contain. Empty list means the claim is safe to print.

    Round 436. Two kinds of token are **claims**, not judgement, and both must be traceable to the title or the
    source summary:

    * a **number** - `145` in 为145亿美元收购, when the title says nothing about a price. A number is checkable, so an
      uncheckable one is a fabrication whatever the model meant.
    * a **company-like name** - an ASCII word of four or more letters the source never uses, written with a capital,
      such as `Merit` in 未披露Merit交易金额.

    Prose that synthesises without them - 反映反垄断前置条件 - passes, because that is a reading of the source rather
    than an addition to it.

    Returns the offending tokens so a caller can record *what* was dropped, not just that something was.
    """
    import re as _re

    haystack = source_text.upper()
    bad: list[str] = []
    # Round 466. **The same amount is written several ways, and a substring test only knows one.**
    #
    # Measured 2026-12-08 on the Microbot row: the source said `$30,000,000` and the model wrote 「3000万美元」, so the
    # guard took the token `3000`, failed to find it inside `30,000,000` - the commas - and dropped the whole
    # analysis. The page then read 「模型给过一条，但它引用了标题里没有的 3000」 about a title carrying the number.
    #
    # So a numeric token passes if any of its written forms appears: as written, without separators, and scaled by
    # 万/亿/million/billion. This is a comparison of magnitudes, not a loosening of the rule: `145` still fails when
    # the source has no 145 in any form.
    scrubbed = source_text.replace(",", "")
    #: Round 480. **The same amount in two languages, and the digits move.**
    #:
    #: Measured 2026-12-08 on the day's top story. The model wrote 「为145亿美元收购」; the MedTech Dive article the row
    #: cites says, in 52,323 characters of body text, 「Boston Scientific's planned **$14.5 billion** acquisition of
    #: Penumbra」. `145 * 10^8` and `14.5 * 10^9` are the same money, and round 466's normalisation compared
    #: `14500000000` against the literal `14.5` in the source - so the guard dropped a **correct** judgement and the
    #: page read 「模型给过一条，但它引用了标题里没有的 145」.
    #:
    #: A Chinese amount is `number × scale`; English is `number × scale` too. So both sides are reduced to a plain
    #: value and compared as values, not as digit strings.
    _SCALES = {"亿": 100_000_000, "万亿元": 1_000_000_000_000, "万亿": 1_000_000_000_000,
               "万": 10_000, "billion": 1_000_000_000, "bn": 1_000_000_000,
               "million": 1_000_000, "mn": 1_000_000, "thousand": 1_000}

    def _amounts(text: str) -> set[float]:
        """Every number in `text`, scaled by the unit that follows it, plus the bare number."""
        found: set[float] = set()
        lowered = text.lower()
        for match in _re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(万亿元|万亿|亿|万|billion|bn|million|mn|thousand)?",
                                  lowered):
            raw = match.group(1).replace(",", "")
            try:
                value = float(raw)
            except ValueError:
                continue
            unit = (match.group(2) or "").strip()
            found.add(round(value * _SCALES.get(unit, 1), 2))
            if unit:
                # A unit may sit on the other side of the comparison instead, so keep the bare number too.
                found.add(round(value, 2))
        return found

    source_amounts = _amounts(source_text)
    for number in _re.findall(r"\d+(?:\.\d+)?", claim):
        if number in source_text or number in scrubbed:
            continue
        try:
            magnitude = float(number)
        except ValueError:
            bad.append(number)
            continue
        # The unit that follows this token in the claim decides its scale; without one, try each in turn.
        after = claim[claim.index(number) + len(number):][:6].lower() if number in claim else ""
        unit = next((u for u in _SCALES if after.startswith(u) or (u in after[:3])), "")
        variants = {round(magnitude * _SCALES.get(unit, 1), 2)} if unit else {
            round(magnitude * scale, 2) for scale in (1, 10_000, 100_000_000, 1_000_000_000)}
        if variants & source_amounts:
            continue
        bad.append(number)
    # **No `\b`.** Measured 2026-12-08: 「未披露Merit交易金额」 is Chinese and Latin with no boundary between them, so
    # `\bMerit\b` never matched and the very name this guard exists for passed through. The pattern is a plain ASCII
    # run instead, and the length test below decides whether it looks like a name.
    for word in _re.findall(r"[A-Za-z][A-Za-z0-9&.\-]*", claim):
        if word.upper() in haystack:
            continue
        if len(word) < 3:
            continue
        # `J&J` is a company with two letters and an ampersand; `FDA` (3, no &) is an agency the source usually names.
        if len(word) >= 4 or "&" in word:
            if word[0].isupper() or word.isupper():
                bad.append(word)
    return bad


#: Round 439. Founder rule 4: 每条事实带状态：已完成交割 / 已签约未交割 / 仅公告——三者不得混为一谈.
#:
#: Measured 2026-12-08: the brief carried **no status field on any item**, and the day's most important row was
#: 「Boston Scientific offloads peripheral embolization coils ahead of Penumbra buy」. A reader could not tell whether
#: that deal had closed, was signed but not closed, or was merely announced - which is the one distinction the rule
#: exists for, on the one row where it matters most.
#:
#: The classifier reads **only the words the source used**. It does not infer from the model's summary and it does not
#: guess: a title with none of these markers gets 「源里没说明」, because an unknown status printed as a known one is
#: the error this rule forbids. Order matters - a completed deal often says both 「agreed」 and 「completed」, so the
#: closed markers are tested first.
#: Order matters, and it was measured: 「Acme in talks to buy Beta」 matched 「to buy」 and was labelled 已签约未交割
#: when nothing has been signed. The precedence is **已交割 → 仅公告 → 已签约未交割**, because a completed deal may
#: quote the agreement it closed, and talks may quote the deal they are discussing, but neither may be described as
#: further along than the words support.
_DEAL_STAGE_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("已交割", ("completes", "completed", "closes", "closed", "closing", "完成交割", "交割完成", "已完成",
                "完成收购", "完成出售", "完成剥离")),
    ("仅公告", ("in talks", "explores", "exploring", "considering", "weighs", "磋商", "洽谈", "考虑",
                "正在谈判", "接洽")),
    ("已签约未交割", ("agrees to", "agreed to", "definitive agreement", "signs", "signed", "to acquire",
                      "to buy", "to sell", "to divest", "拟收购", "拟出售", "拟剥离", "签署", "达成协议",
                      "收购协议", "购买协议")),
)

#: Kinds where a deal stage is meaningful. An approval or a clearance has no 交割.
_DEAL_KINDS = frozenset({"merger", "licensing", "divestiture"})


def _deal_stage(item: Mapping[str, Any]) -> str:
    """已完成交割 / 已签约未交割 / 仅公告 / 源里没说明 - decided from the source's own words.

    Returns an empty string for kinds that have no deal stage, so the page does not print a status beside a 510(k)
    clearance.
    """
    if str(item.get("kind") or "") not in _DEAL_KINDS:
        return ""
    text = " ".join([str(item.get("title") or ""), str(item.get("summary") or "")]).lower()
    for label, markers in _DEAL_STAGE_MARKERS:
        if any(marker.lower() in text for marker in markers):
            return label
    return "源里没说明"


def _as_score(item: Mapping[str, Any]) -> int:
    """The model's 1-5 importance, or 0. Mirrors daily._score, but this module cannot import it.

    Round 550. **enrich_with_llm has guarded the write since round 432; the two sorts did not.**

    Measured: int(item.get("importance") or 0) sat in both sort keys — one in pply_seen, one after the model
    call. enrich_with_llm wraps its own assignment in 	ry/except and counts a missing score, so a *newly collected*
    row cannot carry a non-number. But pply_seen sorts the whole day **including rows read back from an earlier
    brief file**, and a file written before round 432 (or edited by hand, or corrupted) is exactly the case the
    renderer's guard was added for. One such row makes the 07:00 brief raise before it is written, which is worse than
    a missing score: the day has no brief at all.

    Anything that is not a whole number scores 0 — the same place daily._score puts it, so the two agree on order.
    """
    raw = item.get("importance")
    if isinstance(raw, bool):
        return 0
    if isinstance(raw, int):
        return max(0, min(5, raw))
    try:
        return max(0, min(5, int(str(raw).strip())))
    except (TypeError, ValueError):
        return 0


def apply_seen(items: list[dict[str, Any]], date: str, seen_path: Path,
               run_date: str = "") -> tuple[list[dict[str, Any]], int]:
    """Cross-date deduplication: an event already reported on an earlier day is marked, not re-published as news.

    The reference site this round was asked to study (daily-hot-tracker) keeps a seen-index for exactly this. Without
    it a story that stays on a feed for three days prints three times, and the reader learns that the brief repeats
    itself. A repeat keeps its row but is sorted after everything new, and says which day first carried it.
    """
    try:
        seen = json.loads(seen_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - no index yet
        seen = {}
    repeats = 0
    # **A backfill is not evidence that an event existed on that date.** The fetch always reads the current feed,
    # so a past `--date` labels the file without changing what the sources return. Writing such a date into the
    # index makes it look like the event was seen earlier than anyone actually saw it, and the next real run then
    # reports its whole content as 往期. Record only real runs; a backfill is displayed and never indexed.
    backfilled = bool(run_date) and run_date != date
    if not backfilled:
        for item in items:
            key = str(item.get("event_id") or "")
            first = seen.get(key)
            if first and first < date:
                item["repeat_of"] = first
                repeats += 1
    # **The earliest date wins, not the first one written.** Measured 2026-12-06: `seen.setdefault` kept
    # whatever date happened to run first, so backfilling an earlier day could never take effect - the twelve
    # events a backfilled 2026-12-05 shared with 2026-12-06 stayed tagged `2026-12-06`, and re-running 12-06 then
    # reported **0 repeats** for a day whose whole content had already run. A key that records "first seen" must
    # be able to move backwards, or the word "first" is doing no work.
        for item in items:
            key = str(item.get("event_id") or "")
            existing = seen.get(key)
            if existing is None or date < existing:
                seen[key] = date
    try:
        seen_path.parent.mkdir(parents=True, exist_ok=True)
        seen_path.write_text(json.dumps(seen, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n")
    except Exception:  # noqa: BLE001
        pass
    items.sort(key=lambda item: (1 if item.get("repeat_of") else 0,
                                 KIND_ORDER.get(str(item.get("kind")), 9),
                                 -_as_score(item)))
    return items, repeats


def build(date: str, *, db: Path | None = None, offline: list[dict[str, Any]] | None = None,
          llm: bool = False, seen_path: Path | None = None) -> dict[str, Any]:
    # The date this run actually happened, so the brief can say whether its label is its own date.
    run_date = dt.date.today().isoformat()
    """One day's brief. Every source is tried independently; a failure is recorded, never hidden."""
    names = register_names(db) if db else {}
    fetched: list[dict[str, Any]] = []
    status: list[dict[str, Any]] = []
    if offline is not None:
        fetched = offline
        status = [{"source": "offline", "ok": True, "items": len(offline), "error": ""}]
    else:
        since = date
        for label, function in SOURCES.items():
            try:
                # Round 375. This used to be a hardcoded tuple - `("clearance", "trial")` got the date, everything
                # else was called with no arguments - so a newly registered date-aware source was called with zero
                # arguments and answered `TypeError: source_hkex() missing 1 required positional argument`. Measured
                # on the box 2026-12-06: the brief reported `hkex ok=False items=0` and kept rendering, which is the
                # dangerous part - a source that never runs looks exactly like a source with nothing to say.
                # The table now decides, so `DATE_AWARE` and the call site cannot disagree.
                if label == "filing":
                    items = function(names)  # type: ignore[call-arg]
                elif DATE_AWARE.get(label, False):
                    items = function(since, since)  # type: ignore[call-arg]
                else:
                    items = function()  # type: ignore[call-arg]
                fetched.extend(items)
                # Round 406. A comment above already names the shape - a source that never runs looks exactly like a
                # source with nothing to say - and `ok`/`items` answer only half of it. Measured 2026-12-07: the
                # openFDA 510(k) feed had published nothing since 2026-11-22, fifteen days, and the brief could not
                # say so because the lane carried rows and therefore looked healthy. `newest` is the source's own
                # latest publication date, which is a different fact from how many rows we read, and it is what lets
                # the page tell a quiet source from a stopped one.
                status.append({"source": label, "ok": True, "items": len(items), "error": "",
                               "date_aware": DATE_AWARE.get(label, False),
                               "newest": _newest_of(items),
                               # Round 408: the publisher's own dataset date, when the source reports one. Different
                               # from `newest` - that is the newest row we got, this is whether the publisher is still
                               # updating. Measured 2026-12-07: openFDA's was 2026-11-23, fourteen days before the run.
                               "dataset_updated": _dataset_date_of(items)})
            except Exception as error:  # noqa: BLE001
                status.append({"source": label, "ok": False, "items": 0,
                               "error": f"{type(error).__name__}: {error}"[:120],
                               "date_aware": DATE_AWARE.get(label, False), "newest": "",
                               "dataset_updated": ""})
    items = rank(normalise(fetched, names))
    attached = attach_context(items, db)

    model_report: dict[str, Any] = {"used": False, "reason": "本次没有要求调用模型"}
    if llm:
        key = load_key()
        if key:
            items, model_report = enrich_with_llm(items, key=key, model=model_name())
            # Re-sort now that the model has changed kinds and written importance scores.
            items.sort(key=lambda item: (1 if item.get("repeat_of") else 0,
                                         KIND_ORDER.get(str(item.get("kind")), 9),
                                         -_as_score(item)))
        else:
            model_report = {"used": False, "reason": "没有找到 DEEPSEEK_API_KEY"}

    repeats = 0
    if seen_path is not None:
        items, repeats = apply_seen(items, date, seen_path, run_date)

    # Round 532. After the model has decided kinds, so the filter is on the final classification rather than on what the
    # 510(k) lane guessed. A direct lookup on `product_code_class`, measured at 0.000–0.001 s per code.
    attach_product_codes(items, db)

    by_kind: dict[str, int] = {}
    for item in items:
        by_kind[str(item.get("kind"))] = by_kind.get(str(item.get("kind")), 0) + 1
    if model_report.get("used"):
        method = ("DeepSeek 分类与摘要：模型判定事件类别、写 25 字以内中文摘要、给 1-5 的重要性分。"
                  "去重按标识符（K 号 / P 号 / NCT / accession）否则按标题归一，并与往期简报的索引比对，"
                  "旧事件标注首次出现在哪一天，排在所有新事件之后。"
                  "模型看到标题、来源摘要，以及采集到时附带的官方召回原因/措施原文；看不到也改不了 URL——链接永远来自采集到的原文。")
    else:
        method = ("规则筛选：事件类别由标题与摘要里的词判定；去重按标识符（K 号 / P 号 / NCT / accession）"
                  "否则按标题归一；排序先按类别，再按同一事件被多少来源报道，再按时间。"
                  f"**没有调用语言模型**——{model_report.get('reason')}。")
    return {
        "schema": "medradar.daily.v1",
        "date": date,
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "method": method,
        "model": model_report,
        "sources": status,
        "backfilled": run_date != date,
        # Split so a backfilled page can say which of its rows are real history.
        "date_aware_sources": [k for k, v in DATE_AWARE.items() if v],
        "snapshot_only_sources": [k for k, v in DATE_AWARE.items() if not v],
        "run_date": run_date,
        "counts": {"items": len(items), "by_kind": by_kind,
                   "linked_to_register": sum(1 for item in items if item.get("entity_duns")),
                   "with_archive_reading": attached,
                   "repeats": repeats},
        "items": items,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch one day's medtech events into a dated brief.")
    parser.add_argument("--date", default=dt.date.today().isoformat())
    parser.add_argument("--out", default="", help="default data/radar/daily/<date>.json")
    parser.add_argument("--db", default="/srv/medradar/reference_slim.db")
    parser.add_argument("--stdout", action="store_true")
    parser.add_argument("--offline-selftest", action="store_true")
    parser.add_argument("--llm", action="store_true",
                        help="classify and summarise with DeepSeek (needs DEEPSEEK_API_KEY)")
    parser.add_argument("--no-seen", action="store_true", help="skip the cross-date seen index")
    args = parser.parse_args()

    if args.offline_selftest:
        offline = [
            {"source": "A", "source_kind": "news", "title": "Boston Scientific wins FDA approval for IVL catheter",
             "summary": "", "url": "https://example.test/a", "published_raw": "d", "kind": "approval"},
            {"source": "B", "source_kind": "news", "title": "Boston Scientific wins FDA approval for IVL catheter",
             "summary": "", "url": "https://example.test/b", "published_raw": "d", "kind": "approval"},
            {"source": "C", "source_kind": "clearance", "title": "X 获 510(k)", "summary": "",
             "url": "https://example.test/c", "published_raw": "d", "kind": "clearance", "k_number": "K1"},
        ]
        brief = build(args.date, db=None, offline=offline)
        brief["items"] = [{"event_id": i["event_id"], "title": i["title"], "kind": i["kind"],
                           "sources": len(i["sources"])} for i in brief["items"]]
        print(json.dumps(brief, ensure_ascii=False, indent=2))
        return 0

    db = Path(args.db) if args.db and Path(args.db).exists() else None
    # **The seen-index is operator data, not code.** Measured 2026-12-06: pointing the runner at the release copy
    # of this file moved `ROOT` to `/srv/medradar/radar/releases/<release>/`, so the index was written inside the
    # release and disappeared on the next deploy - silently, with the brief still rendering. `MEDRADAR_RADAR_DIR`
    # is where the rest of the site keeps runtime data, so the index follows it and falls back to the repo path
    # only when the variable is absent.
    if args.no_seen:
        seen_path = None
    else:
        radar_root = Path(os.environ.get("MEDRADAR_RADAR_DIR", "") or (ROOT / "data" / "radar"))
        seen_path = radar_root / "daily" / "_seen.json"
    brief = build(args.date, db=db, llm=args.llm, seen_path=seen_path)
    if not any(entry["ok"] for entry in brief["sources"]):
        print("every source failed; nothing written", file=sys.stderr)
        for entry in brief["sources"]:
            print(f"  {entry['source']}: {entry['error']}", file=sys.stderr)
        return 1
    text = json.dumps(brief, ensure_ascii=False, indent=2) + "\n"
    if args.stdout:
        print(text, end="")
        return 0
    out = Path(args.out) if args.out else (ROOT / "data" / "radar" / "daily" / f"{args.date}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {out} · {brief['counts']['items']} items · "
          f"linked {brief['counts']['linked_to_register']} · "
          f"{sum(1 for e in brief['sources'] if e['ok'])}/{len(brief['sources'])} sources ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
