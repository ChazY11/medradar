"""One person's trial record as a server-rendered SVG: person, trials, sponsors.

Why three columns and not a radial layout
-----------------------------------------
Measured 2026-12-05 on 2,709 official rows: **92.5% of people appear in exactly one trial** and
1.4% appear under more than one company. The 92.5 is counted in **distinct trials**, which is
not the same as rows: 180 people hold more than one row and only 178 of them appear in more than
one trial, because a person can be both principal investigator and study chair of the same
registry entry. Counting rows instead gives 92.4 and two people short - verified, and the reason
this sentence is specific about its denominator. A radial picture of that data is a single dot with one
spoke, or a cloud of unrelated dots - it renders the absence of structure rather than the
structure. Three columns keep the only thing that exists: which trials named this person, and which
sponsor each trial belongs to.

Why the NCT numbers are the labels
----------------------------------
The objective asks for edges located by NCT. A trial node that says "a study" cannot be checked; one
that says `NCT04267848` can be walked to `/trials?q=NCT04267848` in one click, with scripts off.

What the picture is allowed to say
----------------------------------
A line means "this trial's registration named this person in this role". It does not mean
employment, endorsement, or influence - `CONSTITUTION.md` 3 forbids reading it that way, and the
caption says so on the page. Organisation names never reach this picture: the caller filters them
with `people.split_officials` first, because the registrar's name column mixes a sponsor's
departments in with its investigators.
"""

from __future__ import annotations

import html
import urllib.parse
from typing import Any, Iterable, Mapping, Sequence

WIDTH = 1000.0
MARGIN_X = 40.0
ROW_H = 32.0
TOP = 96.0
BOTTOM_PAD = 56.0

PERSON_X = WIDTH / 2.0
TRIAL_X = 250.0
SPONSOR_X = WIDTH - 190.0

PERSON_R = 34.0
NODE_H = 22.0

ROLE_LABEL = {
    "PRINCIPAL_INVESTIGATOR": "主要研究者",
    "STUDY_CHAIR": "研究主席",
    "STUDY_DIRECTOR": "研究负责人",
}


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _sponsor_label(name: str, limit: int = 26) -> str:
    text = (name or "").strip()
    if not text:
        return "（未登记申办方）"
    return text if len(text) <= limit else text[:limit - 1] + "…"


def render_person_graph(person: str, trials: Sequence[Mapping[str, Any]]) -> str:
    """Draw one person's trials and the sponsors behind them.

    `trials` is one dict per NCT id: {"nct_id", "title", "sponsor", "role", "status"}. Callers pass
    people only - the organisation filter is theirs to apply, because it needs the sponsor name and
    this function must not silently drop rows the caller has not decided about.
    """
    rows = [dict(trial) for trial in trials if str(trial.get("nct_id") or "").strip()]
    sponsors: list[str] = []
    for trial in rows:
        sponsor = str(trial.get("sponsor") or "").strip()
        if sponsor and sponsor not in sponsors:
            sponsors.append(sponsor)

    height = max(TOP + ROW_H * max(len(rows), 1) + BOTTOM_PAD, 300.0)
    person_y = max(TOP + ROW_H * len(rows) / 2.0, TOP + 40.0)

    parts: list[str] = [
        '<svg class="person-graph" viewBox="0 0 %g %g" role="img" '
        'aria-labelledby="pg-title" xmlns="http://www.w3.org/2000/svg">' % (WIDTH, height),
        '<title id="pg-title">%s 参与的 %d 个试验，及其申办方</title>' % (esc(person), len(rows)),
        '<style>'
        '.person-graph text{font:12px/1.3 system-ui,-apple-system,"Segoe UI",sans-serif;fill:#1f2937}'
        '.person-graph .nm{font-weight:600}'
        '.person-graph .sm{font-size:11px;fill:#6b7280}'
        '.person-graph .node{fill:#f9fafb;stroke:#d1d5db;stroke-width:1}'
        '.person-graph .hub{fill:#1d4ed8;stroke:#1e3a8a;stroke-width:1.5}'
        '.person-graph .hubtext{fill:#ffffff;font-weight:600;font-size:13px}'
        '.person-graph a{text-decoration:none}'
        '.person-graph a:hover .node{stroke:#1d4ed8;stroke-width:2}'
        '.person-graph .edge{stroke:#9ca3af;stroke-width:1.2;fill:none}'
        '</style>',
    ]

    # ---- edges first, so nodes sit on top of them
    for index, trial in enumerate(rows):
        y = TOP + ROW_H * index + NODE_H / 2.0
        parts.append('<path class="edge" d="M%g %g C%g %g, %g %g, %g %g"/>' % (
            PERSON_X - PERSON_R, person_y, PERSON_X - PERSON_R - 60, person_y,
            TRIAL_X + 90, y, TRIAL_X + 92, y))
        sponsor = str(trial.get("sponsor") or "").strip()
        if sponsor:
            sponsor_index = sponsors.index(sponsor)
            sponsor_y = TOP + ROW_H * sponsor_index + NODE_H / 2.0
            parts.append('<path class="edge" d="M%g %g L%g %g"/>' % (
                TRIAL_X - 92, y, SPONSOR_X - 92, sponsor_y))

    # ---- the person, in the middle
    parts.append('<circle class="hub" cx="%g" cy="%g" r="%g"/>' % (PERSON_X, person_y, PERSON_R))
    parts.append('<text class="hubtext" x="%g" y="%g" text-anchor="middle">%s</text>' % (
        PERSON_X, person_y + 4, esc(person if len(person) <= 12 else person[:11] + "…")))
    parts.append('<text class="sm" x="%g" y="%g" text-anchor="middle">%d 个试验</text>' % (
        PERSON_X, person_y + PERSON_R + 18, len(rows)))

    # ---- trials, left, each one a link
    for index, trial in enumerate(rows):
        y = TOP + ROW_H * index
        nct = str(trial.get("nct_id") or "")
        role = ROLE_LABEL.get(str(trial.get("role") or ""), str(trial.get("role") or ""))
        href = "/trials?q=%s" % urllib.parse.quote(nct)
        parts.append(
            '<a href="%s"><rect class="node" x="%g" y="%g" width="184" height="%g" rx="4"/>'
            '<text class="nm" x="%g" y="%g">%s</text>'
            '<text class="sm" x="%g" y="%g">%s</text></a>' % (
                esc(href), TRIAL_X - 92, y, NODE_H, TRIAL_X - 82, y + 15, esc(nct),
                TRIAL_X - 82, y + 15 + 13, esc(role)))

    # ---- sponsors, right, de-duplicated
    for index, sponsor in enumerate(sponsors):
        y = TOP + ROW_H * index
        href = "/company?q=%s" % urllib.parse.quote(sponsor)
        parts.append(
            '<a href="%s"><rect class="node" x="%g" y="%g" width="184" height="%g" rx="4"/>'
            '<text class="nm" x="%g" y="%g">%s</text></a>' % (
                esc(href), SPONSOR_X - 92, y, NODE_H, SPONSOR_X - 82, y + 15,
                esc(_sponsor_label(sponsor))))

    parts.append('</svg>')
    return "".join(parts)


__all__ = ["render_person_graph"]
