"""First-party medical-device notices, one identity per regulator reference.

A notice is a publication, not a verdict about a device, incident or recall.
Keep the clocks and labels from the listing. Never infer incident dates, fault,
risk or a manufacturer's identity from a product name. No PDFs are mirrored.
"""
from __future__ import annotations

import html
import http.client
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

from .schema import Entity, Event, Evidence
from .window import phase_of_hours

BFARM = {
    "de": "https://www.bfarm.de/SiteGlobals/Functions/RSSFeed/DE/Medizinprodukte/Kundeninfo/RSSNewsfeed.xml?nn=597716",
    "en": "https://www.bfarm.de/SiteGlobals/Functions/RSSFeed/EN/Kundeninfo/RSSNewsfeed.xml?nn=708434",
}
UK_SEARCH = ("https://www.gov.uk/api/search.json?filter_organisations=medicines-and-healthcare-products-regulatory-agency"
             "&filter_format=medical_safety_alert&order=-public_timestamp&count=100&fields=title%2Clink%2Cpublic_timestamp")
FDA_LIST = ("https://www.fda.gov/medical-devices/medical-device-safety/"
            "medical-device-recalls-and-early-alerts")
ANSM_LIST = "https://ansm.sante.fr/actualites/?filter%5Bcategories%5D%5B%5D=94"
ANSM_MAX_PAGES = 50
MEDWATCH_RSS = ("https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/"
                "medwatch/rss.xml")
#: MedWatch RSS mixes device early alerts (already covered by ``fda_device_alerts``) with
#: device safety communications and provider letters (the two unique device channels below),
#: plus general food/drug recalls. Only the two unique device paths are admitted here.
MEDWATCH_DEVICE_PREFIXES = {
    "/medical-devices/safety-communications/": "安全通讯",
    "/medical-devices/letters-health-care-providers/": "医护人员信件",
}
LABELS = {
    "bfarm_fsn": "德国 BfArM",
    "mhra_fsn": "英国 MHRA",
    "fda_device_alerts": "美国 FDA",
    "ansm_alerts": "法国 ANSM",
    "medwatch_alerts": "FDA MedWatch",
}


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "MedRadar/1.0 (+https://medradar.icu)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                if urlsplit(response.url).netloc != urlsplit(url).netloc or not response.url.startswith("https://"):
                    raise ValueError("unexpected regulator redirect")
                data = response.read(2_000_001)
            if len(data) > 2_000_000:
                raise ValueError("regulator response exceeds 2 MB")
            return data
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionResetError, http.client.HTTPException):
            if attempt == 2:
                raise
            time.sleep(1.0 * (attempt + 1))
    raise RuntimeError("unreachable")


def _clean(value: str) -> str:
    return " ".join(value.split())


def _utc(moment: datetime) -> str:
    if moment.tzinfo is None:
        raise ValueError("missing time zone")
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Notice:
    source: str
    reference: str
    kind: str
    product: str
    issuer: str
    published: str
    url: str
    quote: str
    location: str
    language: str = "en"
    area: str = ""

    @property
    def key(self):
        return self.source + ":" + self.reference

    def payload(self) -> dict:
        return asdict(self)

    def event(self, *, now: datetime) -> Event:
        label = LABELS[self.source]
        subject = f"{self.issuer} · {self.product}" if self.issuer else self.product
        published = datetime.fromisoformat(self.published)
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        age = now - published
        return Event(
            event_type="safety_event", status="announced",
            title=f"{label} · {self.kind} · {subject}"[:300],
            summary=f"{label} · {self.kind} · {subject}。日期为监管公开列表日期，非事故或企业行动日。"[:1200],
            # A reference survives corrections to product names and translations.
            # There is no known incident date. Do not invent one to make a join.
            entities=[Entity(label, "regulator"), Entity(self.key, "notice", raw=self.reference)],
            evidence=[Evidence(self.url, self.source, self.published, self.quote[:200], self.location)],
            regions=[{"bfarm_fsn": "DE", "mhra_fsn": "GB", "fda_device_alerts": "US",
                      "ansm_alerts": "FR", "medwatch_alerts": "US"}[self.source]],
            source_published_at=self.published, first_detected_at=_utc(now),
            discovery_phase=phase_of_hours(age.total_seconds() / 3600) if age >= timedelta(0) else "backfill",
            confidence=0.9, importance=0.7,
            extra={"regulator": label, "notice_id": self.reference, "notice_kind": self.kind,
                   "product": self.product, "issuer": self.issuer, "area": self.area,
                   "language": self.language, "listing_date": self.published[:10]},
        )


def bfarm(data: bytes, lang: str) -> list[Notice]:
    """RSS feeds differ both in membership and posting time. The shared key is the reference."""
    if b"<!DOCTYPE" in data.upper():
        raise ValueError("unexpected DTD in BfArM feed")
    rows = []
    for item in ElementTree.fromstring(data).findall("./channel/item"):
        url = (item.findtext("link") or "").strip()
        match = re.fullmatch(r"https://www\.bfarm\.de/SharedDocs/Kundeninfos/" + lang.upper()
                             + r"/\d+/\d{4}/(\d+-\d{2})_kundeninfo_" + lang + r"\.html", url)
        title = _clean(item.findtext("title") or "")
        if not match or not title:
            raise ValueError("unknown BfArM reference format")
        when = _utc(parsedate_to_datetime(item.findtext("pubDate") or ""))
        prefix, separator = (("Urgent Field Safety Notice for ", " by ") if lang == "en" else
                             ("Dringende Sicherheitsinformation zu ", " von "))
        product, _, issuer = title.removeprefix(prefix).rpartition(separator)
        if not title.startswith(prefix) or not product:
            product, issuer = title, ""
        rows.append(Notice("bfarm_fsn", match[1], "现场安全通告", product, issuer, when,
                           url, title, "BfArM RSS · " + match[1], lang))
    if not rows:
        raise ValueError("BfArM feed has no items")
    return rows


class _Blocks(HTMLParser):
    """Read named blocks and their links, retaining nested text, not markup."""

    def __init__(self, html: str, tags: tuple[str, ...]):
        super().__init__()
        self.tags = tags
        self.blocks = []
        self.current = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in self.tags:
            self.current = (tag, dict(attrs), [], [])
        if tag == "a" and self.current:
            self.current[3].append(dict(attrs))

    def handle_data(self, text):
        if self.current:
            self.current[2].append(text)

    def handle_endtag(self, tag):
        if self.current and tag == self.current[0]:
            name, attrs, parts, links = self.current
            self.blocks.append((name, attrs, _clean("".join(parts)), links))
            self.current = None


def mhra_week(data: bytes, path: str) -> list[Notice]:
    doc = json.loads(data)
    if doc["base_path"] != path or doc.get("withdrawn_notice"):
        raise ValueError("unexpected or withdrawn MHRA listing")
    published = _utc(datetime.fromisoformat(doc["first_published_at"].replace("Z", "+00:00")))
    rows = []
    heading = fragment = ""
    for tag, attrs, text, links in _Blocks(doc["details"]["body"], ("h2", "h3", "p")).blocks:
        if tag in ("h2", "h3"):
            # The same series uses h2 on 16–20 Nov and h3 on 23–27 Nov.
            heading = text if attrs.get("id") not in ("overview", "latest-fsns") else ""
            fragment = attrs.get("id", "")
        elif heading and re.search(r"\bMHRA reference", text, re.I):
            ref = re.search(r"\b\d{7,10}\b", text)
            if not ref or not re.fullmatch("[a-z0-9-]+", fragment):
                raise ValueError("unknown MHRA reference or anchor")
            issuer, _, product = heading.partition(": ")
            if not product:
                product, issuer = heading, ""
            rows.append(Notice("mhra_fsn", ref[0], "现场安全通告", product, issuer, published,
                               "https://www.gov.uk" + path + "#" + fragment, heading, "MHRA reference " + ref[0]))
            # A patient letter and a manufacturer notice may share one reference.
            # Keep distinct references, but do not count attachments as notices.
    if not rows:
        raise ValueError("no individual MHRA references in weekly listing")
    return list({row.reference: row for row in rows}.values())


def fda(data: bytes) -> list[Notice]:
    """FDA's device-only index distinguishes early alerts from confirmed recalls."""
    rows = []
    for chunk in re.findall(r"<tr\b[^>]*>(.*?)</tr>", data.decode("utf-8"), re.I | re.S):
        cells = _Blocks(chunk, ("td",)).blocks
        if len(cells) != 4 or not re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", cells[0][2]):
            continue
        day = datetime.strptime(cells[0][2], "%m/%d/%Y").date().isoformat()
        status = cells[3][2].lower()
        if status == "recall confirmed":
            kind = "召回确认通告"
        elif status.startswith("early alert"):
            kind = "早期警示"
        else:
            raise ValueError("unknown FDA device alert status")
        if not cells[1][3]:
            raise ValueError("missing FDA alert link")
        link = cells[1][3][0]
        url = urljoin(FDA_LIST, link["href"])
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc != "www.fda.gov" or not parts.path.startswith("/medical-devices/"):
            raise ValueError("off-site FDA notice link")
        ref = link.get("data-entity-uuid") or parts.path.rstrip("/").split("/")[-1]
        if not ref or not cells[1][2]:
            raise ValueError("missing FDA alert identity")
        rows.append(Notice("fda_device_alerts", ref, kind, cells[1][2], "", day, url,
                           cells[1][2], "FDA · " + cells[3][2], area=cells[2][2]))
    if not rows:
        raise ValueError("FDA returned no device notices; check table shape")
    return rows


def ansm(data: bytes, *, allow_empty: bool = False) -> list[Notice]:
    """ANSM category 94 (medical devices / IVDs) publication listing.

    Measured 2026-12-29: 47 notices over 4 pages (2017-03-14 .. 2026-04-30), 14 per page on
    pages 1-3 and 5 on page 4. A notice anchor has class ``news-item``, a ``title``, a local
    ``/actualites/<slug>`` href and inner ``PUBLIÉ LE dd/mm/yyyy`` (some also show a separate
    ``MIS À JOUR LE`` date). The first date is the listing publication date; never infer an
    incident date or a manufacturer from the title.
    """
    text = data.decode("utf-8", "replace")
    rows: list[Notice] = []
    for chunk in re.findall(
        r'<a\b[^>]*class="[^"]*news-item[^"]*"[^>]*>.*?</a>', text, re.I | re.S
    ):
        href_match = re.search(r'\bhref="([^"]+)"', chunk, re.I)
        title_match = re.search(r'\btitle="([^"]*)"', chunk, re.I)
        if not href_match or not title_match:
            raise ValueError("ANSM notice anchor missing href or title")
        href = html.unescape(href_match.group(1)).strip()
        title = _clean(html.unescape(title_match.group(1)))
        if not re.fullmatch(r"/actualites/[a-z0-9][a-z0-9-]*", href):
            raise ValueError("unexpected ANSM notice link: " + href[:120])
        if not title:
            raise ValueError("missing ANSM notice title")
        inner = html.unescape(re.sub(r"<[^>]+>", " ", chunk))
        date_match = re.search(r"PUBLI[\u00c9E] LE\s+(\d{2}/\d{2}/\d{4})", inner, re.I)
        if not date_match:
            raise ValueError("missing ANSM publication date")
        try:
            published = datetime.strptime(date_match.group(1), "%d/%m/%Y").date().isoformat()
        except ValueError as error:
            raise ValueError("invalid ANSM publication date") from error
        slug = href.rsplit("/", 1)[-1]
        rows.append(Notice(
            "ansm_alerts", slug, "医疗器械监管决定", title, "", published,
            "https://ansm.sante.fr" + href, title, "ANSM actualités · catégorie 94",
            language="fr",
        ))
    if not rows and not allow_empty:
        raise ValueError("ANSM returned no device notices; check category 94 listing shape")
    return rows


def medwatch(data: bytes) -> list[Notice]:
    """Device-unique channels of FDA's MedWatch Safety Alerts RSS.

    Measured 2026-12-29: 20 feed items. 15 pointed at ``/medical-devices/medical-device-recalls-
    and-early-alerts/`` and are already ingested by ``fda_device_alerts``; three were general
    ``/safety/recalls-market-withdrawals-safety-alerts/`` items (mixed food/drug/consumer); the
    two unique device items were one safety communication and one provider letter. Excluding the
    already-covered early-alert path is deliberate cross-channel dedupe, not a silent drop.

    A valid feed with zero unique-device items is a quiet result. A feed with no ``item`` at
    all, a missing title/link/pubDate or a non-FDA host is a shape error and raises.
    """
    if b"<!DOCTYPE" in data.upper():
        raise ValueError("unexpected DTD in MedWatch feed")
    root = ElementTree.fromstring(data)
    items: list[dict[str, str]] = []
    for node in root.iter():
        if node.tag.split("}")[-1] != "item":
            continue
        items.append({child.tag.split("}")[-1]: (child.text or "").strip() for child in node})
    if not items:
        raise ValueError("MedWatch feed has no items")
    rows: list[Notice] = []
    for item in items:
        title = _clean(item.get("title") or "")
        link = html.unescape(item.get("link") or "").strip()
        raw_published = item.get("pubDate") or ""
        if not title or not link or not raw_published:
            raise ValueError("MedWatch item missing title, link or pubDate")
        parts = urlsplit(link)
        if parts.scheme not in ("http", "https") or parts.netloc.lower() not in ("www.fda.gov", "fda.gov"):
            raise ValueError("unexpected MedWatch notice host")
        kind = next((value for prefix, value in MEDWATCH_DEVICE_PREFIXES.items()
                     if parts.path.startswith(prefix)), None)
        if kind is None:
            # Known non-unique channels (early alerts / general recalls) are intentionally skipped.
            continue
        slug = parts.path.rstrip("/").rsplit("/", 1)[-1]
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
            raise ValueError("missing or invalid MedWatch notice slug")
        when = _utc(parsedate_to_datetime(raw_published))
        url = "https://www.fda.gov" + parts.path
        rows.append(Notice(
            "medwatch_alerts", slug, kind, title, "", when, url, title,
            "MedWatch RSS · " + kind, language="en",
        ))
    return rows


def collect(source: str, *, now: datetime, days: int, get=fetch) -> list[Notice]:
    cutoff = (now - timedelta(days=days)).date().isoformat()
    if source == "bfarm_fsn":
        stream = [n for lang, url in BFARM.items() for n in bfarm(get(url), lang)]
    elif source == "mhra_fsn":
        # Deliberately no 'device' query: weekly headings do not contain it.
        results = json.loads(get(UK_SEARCH))["results"]
        weeks = [r for r in results if re.fullmatch(r"/drug-device-alerts/field-safety-notices-[a-z0-9-]+", r["link"])]
        if not weeks:
            raise ValueError("no MHRA weekly listings in search results")
        stream = []
        for row in weeks[:6]:
            if row["public_timestamp"][:10] >= cutoff:
                path = row["link"]
                stream.extend(mhra_week(get("https://www.gov.uk/api/content" + path), path))
    elif source == "fda_device_alerts":
        stream = fda(get(FDA_LIST))
    elif source == "ansm_alerts":
        stream = []
        for page in range(1, ANSM_MAX_PAGES + 1):
            url = ANSM_LIST + (("&page=" + str(page)) if page > 1 else "")
            rows = ansm(get(url), allow_empty=page > 1)
            if not rows:
                break
            stream.extend(rows)
            if min(row.published[:10] for row in rows) < cutoff:
                break
    elif source == "medwatch_alerts":
        stream = medwatch(get(MEDWATCH_RSS))
    else:
        raise ValueError("unknown regulator")
    # Keep both languages for the evidence trail. The writer collapses references.
    def in_window(n: Notice) -> bool:
        return cutoff <= n.published[:10] and n.published <= _utc(now)

    return sorted(filter(in_window, stream), key=lambda n: n.published, reverse=True)
