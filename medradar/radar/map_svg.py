"""The technology map as one server-rendered SVG.

Why SVG
-------
``PRODUCT_VISION.md`` asks for one HTTP response per page, the numbers already in it, no
JavaScript requirement, and a page that prints. A server-rendered SVG satisfies all four; a
force-directed canvas does not, and it would also need a library the project does not ship.

Why not a chart of counts
-------------------------
The picture states only what the store proves: how many distinct records cite each topic (node
area) and how often two topics are related (chord width). It deliberately does not rank companies,
draw a trend, or imply that a bigger circle means a better product - ``CONSTITUTION.md`` 3 forbids
reading a count as anything but a count.

Every node links to ``/topic?id=``, so the whole picture is walkable with the keyboard and works
with scripts off.
"""

from __future__ import annotations

import html
import math
from typing import Any, Iterable, Mapping

WIDTH = 1130.0
HEIGHT = 780.0
CENTER_X = WIDTH / 2.0
CENTER_Y = HEIGHT / 2.0 - 4
RADIUS_X = 350.0
RADIUS_Y = 248.0

#: One colour per taxonomy family. Chosen to stay distinguishable in print and for the common
#: forms of colour blindness: the hues differ in lightness as well as in hue.
FAMILY_COLOUR = {
    "alarms": "#c2410c",
    "decision_support": "#7c3aed",
    "electrocardiography": "#b91c1c",
    "haemodynamics": "#0e7490",
    "integration": "#15803d",
    "oxygenation": "#a21caf",
    "platform": "#1d4ed8",
    "ventilation": "#b45309",
}

FAMILY_LABEL_ZH = {
    "alarms": "报警",
    "decision_support": "决策支持",
    "electrocardiography": "心电",
    "haemodynamics": "血流动力学",
    "integration": "集成",
    "oxygenation": "血氧",
    "platform": "平台",
    "ventilation": "通气与体温",
}


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _node_area(documents: int) -> float:
    """Radius from document count: area proportional to the count, capped so a huge topic cannot
    swallow the picture."""
    return max(15.0, min(50.0, 4.0 * math.sqrt(max(int(documents or 0), 1))))


def _place(topics: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[Mapping[str, Any]]] = {}
    for topic in topics:
        grouped.setdefault(str(topic.get("family") or "other"), []).append(topic)
    # Heavy families start at twelve o'clock so the first thing a reader sees is the biggest
    # branch of the field, not whichever family happened to sort first.
    families = sorted(grouped, key=lambda name: -sum(int(t.get("documents_total") or 0)
                                                    for t in grouped[name]))
    step = 2 * math.pi / max(len(topics), 1)
    angle = -math.pi / 2
    placed: list[dict[str, Any]] = []
    for family in families:
        members = sorted(grouped[family], key=lambda t: -int(t.get("documents_total") or 0))
        for member in members:
            placed.append({
                "topic": member,
                "family": family,
                "x": CENTER_X + RADIUS_X * math.cos(angle),
                "y": CENTER_Y + RADIUS_Y * math.sin(angle),
                "angle": angle,
                "r": _node_area(int(member.get("documents_total") or 0)),
            })
            angle += step
    return placed


def render_technology_map(topics: Iterable[Mapping[str, Any]],
                          topic_links: Iterable[Mapping[str, Any]] | None = None) -> str:
    """Return an ``<svg>`` element, or an empty string when there is nothing to draw.

    Empty means the caller prints its own gap note: an SVG with no topics would look like a
    rendering bug rather than an absent dataset.
    """
    topics = list(topics or [])
    links = list(topic_links or [])
    if not topics:
        return ""

    placed = _place(topics)
    index = {str(node["topic"].get("topic_id")): node for node in placed}
    heaviest = max([int(link.get("weight") or 0) for link in links] or [1])
    total_documents = sum(int(t.get("documents_total") or 0) for t in topics)

    out: list[str] = []
    add = out.append
    add('<svg class="tech-map" xmlns="http://www.w3.org/2000/svg" '
        'xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 %g %g" width="100%%" '
        'role="img" aria-label="科技地图：%d 个技术主题及其关联强度">' % (
            WIDTH, HEIGHT, len(topics)))

    # Chords first so the nodes sit on top of them. A quadratic through the middle turns the ring
    # into a chord diagram without a layout pass on the client.
    add('<g class="tech-map-links" fill="none">')
    for link in sorted(links, key=lambda item: int(item.get("weight") or 0)):
        left = index.get(str(link.get("a")))
        right = index.get(str(link.get("b")))
        if left is None or right is None:
            continue
        weight = int(link.get("weight") or 0)
        same_family = left["family"] == right["family"]
        width = 0.6 + 4.2 * (weight / float(heaviest)) ** 0.55
        mid_x = (left["x"] + right["x"]) / 2.0
        mid_y = (left["y"] + right["y"]) / 2.0
        ctrl_x = mid_x + (CENTER_X - mid_x) * 0.55
        ctrl_y = mid_y + (CENTER_Y - mid_y) * 0.55
        add('<path d="M%.1f,%.1f Q%.1f,%.1f %.1f,%.1f" stroke="%s" stroke-width="%.2f" '
            'stroke-opacity="%.2f"><title>%s ↔ %s：共现 %d 次</title></path>' % (
                left["x"], left["y"], ctrl_x, ctrl_y, right["x"], right["y"],
                FAMILY_COLOUR.get(str(left["family"]), "#475569"), width,
                0.55 if same_family else 0.24,
                _esc(left["topic"].get("label_zh") or left["topic"].get("topic_id")),
                _esc(right["topic"].get("label_zh") or right["topic"].get("topic_id")), weight))
    add("</g>")

    add('<g class="tech-map-nodes">')
    for node in placed:
        topic = node["topic"]
        topic_id = str(topic.get("topic_id") or "")
        colour = FAMILY_COLOUR.get(str(node["family"]), "#475569")
        label = topic.get("label_zh") or topic.get("label_en") or topic_id
        documents = int(topic.get("documents_total") or 0)
        anchor_x = node["x"] + (node["r"] + 9) * math.cos(node["angle"])
        anchor_y = node["y"] + (node["r"] + 9) * math.sin(node["angle"])
        cos = math.cos(node["angle"])
        anchor = "middle" if abs(cos) <= 0.35 else ("start" if cos > 0 else "end")
        add('<g><a xlink:href="/topic?id=%s" href="/topic?id=%s">' % (_esc(topic_id), _esc(topic_id)))
        add('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" fill-opacity="0.15" stroke="%s" '
            'stroke-width="2"><title>%s · %s\n%s\n%d 条文档引用</title></circle>' % (
                node["x"], node["y"], node["r"], colour, colour, _esc(topic_id),
                _esc(node["family"]), _esc(topic.get("description") or ""), documents))
        add('<text x="%.1f" y="%.1f" text-anchor="%s" font-size="15" font-weight="600">%s</text>' % (
            anchor_x, anchor_y, anchor, _esc(label)))
        add('<text x="%.1f" y="%.1f" text-anchor="%s" font-size="12" fill="#475569">'
            '%s 条文档</text>' % (anchor_x, anchor_y + 16, anchor, format(documents, ",")))
        add("</a></g>")
    add("</g>")

    # Legend, bottom left: colour means family, and the number is how many topics are in it.
    family_counts: dict[str, int] = {}
    for topic in topics:
        family = str(topic.get("family") or "other")
        family_counts[family] = family_counts.get(family, 0) + 1
    legend_y = HEIGHT - 30.0 - 18.0 * len(family_counts)
    add('<g class="tech-map-legend">')
    for family in sorted(family_counts, key=lambda name: FAMILY_LABEL_ZH.get(name, name)):
        add('<rect x="30" y="%.1f" width="11" height="11" rx="2.5" fill="%s"/>' % (
            legend_y - 9, FAMILY_COLOUR.get(family, "#475569")))
        add('<text x="47" y="%.1f" font-size="12" fill="#64748b">%s · %d 个主题</text>' % (
            legend_y, _esc(FAMILY_LABEL_ZH.get(family, family)), family_counts[family]))
        legend_y += 18.0
    add("</g>")

    add('<text x="%.1f" y="%.1f" text-anchor="end" font-size="11.5" fill="#64748b">'
        '圆圈面积 = 引用该主题的不同记录数；连线粗细 = 两个主题的共现次数；'
        # 第 292 轮实测：这句原先把 113 和页头的 131,072 叫同一个名词，而后者是**全图边**。
        # 两者差三个数量级。这里说的是**主题之间**的连线，必须写明。
        '颜色 = 技术族。%d 个主题、%d 条主题间连线（两主题共现即为一条），合计 %s 条记录引用，'
        '全部来自同一次图快照。</text>' % (
            WIDTH - 30, HEIGHT - 26, len(topics), len(links), format(total_documents, ",")))
    add("</svg>")
    return "".join(out)
