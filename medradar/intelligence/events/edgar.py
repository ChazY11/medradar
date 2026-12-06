"""SEC EDGAR filings as a **commercial** signal, not only a financial one.

Why this exists (founder directive 001, round 112)
--------------------------------------------------
Round 111 found that the radar only ever read `companyfacts` — twelve numeric XBRL tags. Numbers with no counterparty. This module reads what the
company actually told the market, and it does so through EDGAR's **structured metadata** before it reads a word of prose:

* every 8-K carries item codes, and those codes are the company's own classification of the event. `2.01` *is* "completion of acquisition or
  disposition of assets"; `1.01` *is* "entry into a material definitive agreement" (licensing, supply, joint development); `5.02` *is* a leadership
  change. Reading the code first means a deal is classified by the filer, not by our guess at their sentence;
* the prose is read only where names and dates are needed, and only for the codes that carry a commercial event — a bounded number of documents per
  company per run, because politeness is a requirement, not a preference (SEC asks for ≤10 requests/second and a real User-Agent; this uses 5/s).

Everything here is public domain material published by the regulator. No credentials, no scraping of a page that forbids it.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Iterable, Iterator

USER_AGENT = "MedRadar research (founder@medradar.icu)"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik}.json"
ARCHIVE = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession_nodash}/{document}"

#: SEC asks for at most 10 requests/second. Five is deliberate headroom: we are one of many clients and a burst is indistinguishable from abuse.
MIN_INTERVAL = 0.20

#: 8-K item codes that carry a commercial event, and the event type each one means. This table is the whole reason 8-K is worth reading: the
#: classification comes from the filer, not from us pattern-matching their English.
ITEM_EVENT_TYPES = {
    "1.01": "licensing",        # 重大确定性协议：授权、供应、联合开发
    "1.02": "corporate_change", # 终止重大协议
    "2.01": "acquisition",      # 完成收购 / 资产处置
    "2.02": "corporate_change", # 经营结果
    "5.02": "corporate_change", # 董监高变动
    "8.01": "other",
}

#: Which codes are worth downloading the document for. `3.01`/`7.01` etc. are governance/notice and carry no counterparty.
NEEDS_DOCUMENT = {"1.01", "1.02", "2.01"}

_LAST_REQUEST = [0.0]


def _throttle() -> None:
    delta = time.monotonic() - _LAST_REQUEST[0]
    if delta < MIN_INTERVAL:
        time.sleep(MIN_INTERVAL - delta)
    _LAST_REQUEST[0] = time.monotonic()


def _get(url: str, timeout: float = 60.0) -> bytes:
    _throttle()
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip, deflate"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            if response.headers.get("Content-Encoding") == "gzip":
                import gzip

                raw = gzip.decompress(raw)
            return raw
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"EDGAR {error.code} for {url}") from error


def normalise_cik(cik: str | int) -> str:
    return f"{int(str(cik).lstrip('0') or 0):010d}"


@dataclass
class Filing:
    cik: str
    form: str
    accession: str
    filed: str
    document: str
    items: str

    @property
    def accession_nodash(self) -> str:
        return self.accession.replace("-", "")

    @property
    def url(self) -> str:
        return ARCHIVE.format(cik=self.cik, accession_nodash=self.accession_nodash, document=self.document)

    def item_codes(self) -> list[str]:
        return [code.strip() for code in (self.items or "").split(",") if code.strip()]


def company_name(cik: str | int) -> str:
    payload = json.loads(_get(SUBMISSIONS.format(cik=normalise_cik(cik))))
    return str(payload.get("name") or "")


def filings(cik: str | int, *, forms: Iterable[str] = ("8-K", "10-Q", "10-K"), since: str = "", limit: int = 200) -> list[Filing]:
    """Recent filings for one company, newest first.

    `since` is an ISO date; an empty value means "whatever the recent block holds". EDGAR's submissions API returns the newest ~1,000 filings in one
    document, so no pagination is needed for a nightly sweep.
    """
    wanted = {form.upper() for form in forms}
    payload = json.loads(_get(SUBMISSIONS.format(cik=normalise_cik(cik))))
    recent = payload.get("filings", {}).get("recent", {}) or {}
    out: list[Filing] = []
    for index, form in enumerate(recent.get("form", [])):
        if str(form).upper() not in wanted:
            continue
        filed = str(recent["filingDate"][index])
        if since and filed < since:
            continue
        out.append(
            Filing(
                cik=normalise_cik(cik),
                form=str(form).upper(),
                accession=str(recent["accessionNumber"][index]),
                filed=filed,
                document=str(recent["primaryDocument"][index]),
                items=str((recent.get("items") or [""] * len(recent["form"]))[index] or ""),
            )
        )
        if len(out) >= limit:
            break
    return out


def document_text(url: str, *, max_bytes: int = 4_000_000) -> str:
    """Filing document as plain text. Bounded, because a 10-K can be tens of megabytes of markup."""
    raw = _get(url)[:max_bytes]
    text = raw.decode("utf-8", errors="replace")
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    for entity, plain in (("&#160;", " "), ("&nbsp;", " "), ("&amp;", "&"), ("&#8217;", "'"), ("&#8220;", '"'), ("&#8221;", '"')):
        text = text.replace(entity, plain)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\s*\n\s*", "\n", text)


def classify_items(items: str) -> tuple[str, str]:
    """(event_type, why) from the 8-K item codes.

    A filing can carry several items; the most commercially specific one wins, because "2.01 + 9.01" is an acquisition with exhibits, not an exhibit
    notice.
    """
    codes = [code.strip() for code in (items or "").split(",") if code.strip()]
    for code in codes:
        if code == "2.01":
            return "acquisition", "8-K item 2.01 完成收购/资产处置"
    for code in codes:
        if code in ITEM_EVENT_TYPES and ITEM_EVENT_TYPES[code] != "other":
            return ITEM_EVENT_TYPES[code], f"8-K item {code}"
    return "other", "8-K 其余条款"


def iter_company_filings(cik: str | int, *, since: str = "", forms: Iterable[str] = ("8-K", "10-Q", "10-K"),
                         limit: int = 60) -> Iterator[Filing]:
    yield from filings(cik, forms=forms, since=since, limit=limit)
