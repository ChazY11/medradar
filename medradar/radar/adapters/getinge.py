"""Getinge official press releases (robots-permitted UK sitemap + article pages).

The UK sitemap is the inventory and carries the operator's timestamp. Only paths under
``/uk/company/news/press-releases/`` enter this source; academy, product and settings pages are
not news. Article text is bounded to a citable excerpt rather than mirrored in full.

The Cardiosave II announcement is also why product identity stays source-specific: this adapter
records the name printed by Getinge and never borrows a K number from an older Cardiosave model.
"""
from __future__ import annotations

import html as html_module
import re
import xml.etree.ElementTree as ET
from typing import Any

from ..adapter import CollectContext
from ..records import MappingResult, Page, RawRecord, Scope, normalize_moment

SITEMAP_URL = "https://www.getinge.com/sitemap.uk.xml"
PRESS_PATH = re.compile(
    r"^https://www\.getinge\.com/uk/company/news/press-releases/"
    r"(?P<year>20\d{2})/(?P<slug>[^/?#]+)/?$", re.I)
TITLE_PATTERN = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
DESCRIPTION_PATTERN = re.compile(
    r'<meta[^>]+name="description"[^>]+content="([^"]*)"', re.IGNORECASE)
ARTICLE_PATTERN = re.compile(
    r"<(?:main|article)\b[^>]*>(.*?)</(?:main|article)>", re.IGNORECASE | re.DOTALL)
SCRIPT_PATTERN = re.compile(
    r"<(script|style|noscript|svg)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
TAG_PATTERN = re.compile(r"<[^>]+>")
EXCERPT_LIMIT = 12_000


class GetingeAdapter:
    source_id = "getinge_official"
    label = "Getinge official press releases"
    adapter_version = "radar-getinge-1"
    declared_cadence_hours = 12.0
    record_types = ("press_release",)
    enabled = True
    access_state = "ENABLED"
    access_reason = None

    def __init__(self, taxonomy, *, sitemap_url: str = SITEMAP_URL, max_new_pages: int = 20) -> None:
        self.taxonomy = taxonomy
        self.sitemap_url = sitemap_url
        self.max_new_pages = int(max_new_pages)

    def plan(self, ctx: CollectContext) -> list[Scope]:
        return [Scope("sitemap")]

    def fetch_page(self, ctx: CollectContext, scope: Scope, cursor: str | None) -> Page:
        if scope.scope_id != "sitemap":
            raise ValueError(f"unknown scope {scope.scope_id!r}")
        entries = _sitemap_entries(ctx.fetcher.get_xml(self.sitemap_url))
        known = ctx.ledger.known_source_records(self.source_id)
        pending = []
        for entry in entries:
            prior = known.get(entry["record_id"])
            if prior is None:
                pending.append(entry)
            elif entry["lastmod"] and prior.get("source_updated_at") and entry["lastmod"] > prior["source_updated_at"]:
                pending.append(entry)
        pending.sort(key=lambda item: (item["lastmod"] or "", item["record_id"]), reverse=True)
        attempted = pending[: self.max_new_pages]
        records: list[RawRecord] = []
        errors: list[str] = []
        for entry in attempted:
            try:
                page_html = ctx.fetcher.get_text(entry["url"]).body
            except Exception as error:  # noqa: BLE001 - one article must not fail the scope
                errors.append(f"{entry['url']}: {type(error).__name__}: {error}")
                continue
            records.append(_record_from_entry(entry, page_html))
        newest = max((entry["lastmod"] for entry in entries if entry["lastmod"]), default=None)
        return Page(
            records=records,
            next_cursor="more" if len(pending) > len(attempted) else None,
            watermark=newest or ctx.watermark,
            note=(f"{len(entries)} press releases, {len(pending)} new or changed, "
                  f"{len(attempted)} fetched, {len(errors)} failed"
                  + (f"; errors: {'; '.join(errors[:3])}" if errors else "")),
        )

    def map_record(self, record: RawRecord, ctx: CollectContext) -> MappingResult:
        from ..classify import RuleMapper, ROLE_VENDOR

        mapping = RuleMapper(self.taxonomy).map(record)
        if not mapping.organization_candidates:
            candidates = tuple(
                {**candidate, "role": ROLE_VENDOR}
                for candidate in self.taxonomy.resolve_organization("Getinge")
            )
            mapping = MappingResult(
                organization_candidates=candidates,
                product_candidates=mapping.product_candidates,
                technology_topics=mapping.technology_topics,
                method_version=mapping.method_version,
                note=mapping.note,
            )
        return mapping


def _sitemap_entries(xml_text: str) -> list[dict[str, Any]]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    namespace = root.tag.split("}", 1)[0] + "}" if root.tag.startswith("{") else ""
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    for node in root.iter(f"{namespace}url"):
        loc = (node.findtext(f"{namespace}loc") or "").strip()
        match = PRESS_PATH.fullmatch(loc)
        if not match or loc in seen:
            continue
        seen.add(loc)
        slug = match.group("slug")
        numeric = slug.split("-", 1)[0]
        if not numeric.isdigit():
            continue
        lastmod_raw = (node.findtext(f"{namespace}lastmod") or "").strip()
        lastmod, _ = normalize_moment(lastmod_raw) if lastmod_raw else (None, "unknown")
        entries.append({
            "url": loc, "record_id": f"getinge:{numeric}",
            "lastmod": lastmod, "year": match.group("year"), "slug": slug,
        })
    return entries


def _record_from_entry(entry: dict[str, Any], html: str) -> RawRecord:
    title_match = TITLE_PATTERN.search(html)
    title = _clean(title_match.group(1)) if title_match else entry["slug"].replace("-", " ")
    title = re.sub(r"\s*(?:Press release|\|\s*Getinge)\s*$", "", title, flags=re.I).strip()
    description_match = DESCRIPTION_PATTERN.search(html)
    description = _clean(description_match.group(1)) if description_match else ""
    excerpt = _article_excerpt(html)
    published = entry.get("lastmod")
    payload = {
        "title": title,
        "description": description,
        "article_excerpt": excerpt,
        "official_url": entry["url"],
        "publisher": "Getinge",
        "source_lastmod": published,
    }
    return RawRecord(
        source="getinge_official",
        source_record_id=entry["record_id"],
        official_identifier=entry["url"],
        record_type="press_release",
        title=title,
        url=entry["url"],
        event_at=published,
        event_at_precision="datetime" if published else "unknown",
        published_at=published,
        published_at_precision="datetime" if published else "unknown",
        source_updated_at=published,
        source_updated_at_precision="datetime" if published else "unknown",
        payload=payload,
        text=" ".join(filter(None, [title, description, excerpt])),
        extra={
            "organization_hint": "Getinge",
            "organization_role": "official_publisher",
            "publisher_hint": "Getinge",
            "product_hint": _product_hint(title),
            "product_identifier": entry["url"],
            "product_codes": [],
            "official_identifier": entry["url"],
        },
    )


def _product_hint(title: str) -> str | None:
    from ..classify import extract_vendor_product

    product = extract_vendor_product(title)
    if product:
        return product
    # Existing rules handle launch/introduce forms. Official portfolio statements more often say
    # "with <Product>"; preserve a roman-numeral generation instead of degrading it to the family.
    match = re.search(r"\bwith\s+([A-Z][A-Za-z0-9]+(?:\s+(?:II|III|IV|V|LS|Plus|Pro))?)\b", title)
    return match.group(1) if match else None


def _article_excerpt(html: str) -> str:
    match = ARTICLE_PATTERN.search(html or "")
    body = match.group(1) if match else str(html or "")
    body = SCRIPT_PATTERN.sub(" ", body)
    return _clean(TAG_PATTERN.sub(" ", body))[:EXCERPT_LIMIT]


def _clean(value: str) -> str:
    return " ".join(html_module.unescape(value).split())
