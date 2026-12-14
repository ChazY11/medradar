"""Recall-specific clocks and record identities installed on the existing daily renderer."""
from __future__ import annotations

from functools import wraps
import html
import re
from typing import Any, Mapping

esc = html.escape


def _recall_time_line(item: Mapping[str, Any], brief_date: str, weight: str, links: str,
                      published_label: Any) -> str:
    """Build the richer recall line only when record-level fields actually exist."""
    extra = item.get("extra") if isinstance(item.get("extra"), Mapping) else {}

    def field(name: str) -> str:
        return str(item.get(name) or extra.get(name) or "").strip()

    initiated = field("event_date_initiated")
    posted = field("event_date_posted")
    detected = field("first_detected_at") or field("detected_at")
    recall_number = field("recall_number")
    record_id = field("cfres_id")
    event_number = field("recall_event_number")
    if not any((initiated, posted, detected, recall_number, record_id, event_number)):
        return ""
    parts = []
    if initiated:
        parts.append('厂商发起 <span title="' + esc(initiated) + '">'
                     + esc(published_label(initiated, brief_date)) + '</span>')
    if posted:
        parts.append('FDA 发布 <span title="' + esc(posted) + '">'
                     + esc(published_label(posted, brief_date)) + '</span>')
    if detected:
        parts.append('本站发现 <span title="' + esc(detected) + '">'
                     + esc(published_label(detected, brief_date)) + '</span>')
    identities = []
    if recall_number:
        identities.append("召回编号 " + recall_number)
    if record_id:
        identities.append("FDA Recall Record ID " + record_id)
    if event_number:
        identities.append("Recall Event ID " + event_number + "（聚合身份，不是详情 Record ID）")
    return ('<p class="small muted">' + weight + " · ".join(parts)
            + ("<br>" + esc(" · ".join(identities)) if identities else "")
            + ' · 原文 ' + links + '</p>')


def _links(item: Mapping[str, Any], safe_href: Any) -> str:
    sources = [source for source in (item.get("sources") or []) if isinstance(source, Mapping)]
    counts: dict[str, int] = {}
    for source in sources:
        name = str(source.get("name") or "")
        counts[name] = counts.get(name, 0) + 1
    seen: dict[str, int] = {}
    rendered = []
    for source in sources:
        name = str(source.get("name") or "")
        seen[name] = seen.get(name, 0) + 1
        label = esc(name) if counts[name] < 2 else f'{esc(name)}（{seen[name]}/{counts[name]}）'
        rendered.append(f'<a href="{safe_href(source.get("url"))}" rel="noopener nofollow">{label}</a>')
    return " · ".join(rendered) or '<span class="muted">没有链接</span>'


def install(daily: Any) -> Any:
    """Wrap ``daily._item`` without editing the large daily module."""
    original = daily._item
    if getattr(original, "_recall_record_clocks_installed", False):
        return original

    @wraps(original)
    def item(item_data: Mapping[str, Any], brief_date: str = "", *args: Any, **kwargs: Any) -> str:
        rendered = original(item_data, brief_date, *args, **kwargs)
        score = item_data.get("importance")
        weight = f'<span class="small muted">重要性 {esc(score)}/5</span> · ' if isinstance(score, int) else ""
        replacement = _recall_time_line(
            item_data, brief_date, weight, _links(item_data, daily.safe_href), daily._published_label)
        if not replacement:
            return rendered
        pattern = re.compile(
            r'<p class="small muted">(?:<span class="small muted">重要性 .*?</span> · )?'
            r'披露时间 .*? · 原文 .*?</p>', re.DOTALL)
        return pattern.sub(lambda _match: replacement, rendered, count=1)

    item._recall_record_clocks_installed = True
    daily._item = item
    return item
