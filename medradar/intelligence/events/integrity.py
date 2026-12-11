"""An event's title must name the entity the event says it is about.

Measured 2026-12-11 (R27) on 1,956 production events: 8 (0.4%) failed this, because tools rewrite
`entities_json` in place while `event_id` is derived from (type, date, parties) and the title stayed from the
source record. The five SEC examples read "UNIVERSITY OF PITTSBURGH … 获 NIH 资助" with subject `AxoGen`.

The predicate is deliberately conservative, because the two ways to be wrong are not symmetric:

* too strict - `BOSTON SCIENTIFIC CORP` vs `Boston Scientific` is flagged for a legal suffix, and 1,856 good rows
  become noise;
* too loose - `Pittsburgh 获资助` with subject `AxoGen` passes, and a corrupted row keeps feeding counts.

Standard library only: the writers, the audit tool and the offline test job all import it.
"""
from __future__ import annotations

import json
import re
from typing import Any, Iterable

#: 组织名里的通用词，不参与匹配——`BOSTON SCIENTIFIC CORP` 与 `Boston Scientific` 是同一个主体。
NOISE = {"corp", "corporation", "inc", "ltd", "llc", "plc", "co", "limited", "company", "group",
         "holdings", "sa", "ag", "gmbh", "the", "of", "and", "a", "pte", "b", "v"}

#: 判为「覆盖」所需的词命中比例。0.6 是拿四类真实行调出来的（见 tests/test_an_event_title_names_its_subject.py）。
COVERAGE = 0.6


class EventTitleSubjectMismatch(ValueError):
    """The event's title does not name the subject its entities claim."""

    def __init__(self, event_id: str, title: str, subjects: Iterable[str]) -> None:
        self.event_id = event_id
        self.title = title
        self.subjects = list(subjects)
        super().__init__(
            f"{event_id}: title {title[:80]!r} does not name the subject(s) {self.subjects[:3]}")


def tokens(text: str) -> list[str]:
    words = re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).split()
    return [word for word in words if word and word not in NOISE]


def title_names_a_subject(title: str, entities: Iterable[Any]) -> bool:
    """Whether some subject entity appears (by ≥COVERAGE of its tokens) in the title.

    No subject at all is not this check's business - it returns True so a different rule can own that case.
    """
    subjects = []
    for item in entities or ():
        if isinstance(item, dict):
            name = item.get("name")
            role = item.get("role")
        else:  # an Entity dataclass from schema.py
            name = getattr(item, "name", None)
            role = getattr(item, "role", None)
        if role != "subject" or not name:
            continue
        subject_tokens = tokens(str(name))
        if subject_tokens:
            subjects.append(subject_tokens)
    if not subjects:
        return True
    title_tokens = set(tokens(title))
    return any(sum(1 for token in subject if token in title_tokens) / len(subject) >= COVERAGE
               for subject in subjects)


def subjects_of(entities: Iterable[Any]) -> list[str]:
    names = []
    for item in entities or ():
        if isinstance(item, dict):
            if item.get("role") == "subject" and item.get("name"):
                names.append(str(item["name"]))
        elif getattr(item, "role", None) == "subject" and getattr(item, "name", None):
            names.append(str(item.name))
    return names


def require_title_names_subject(event_id: str, title: str, entities: Iterable[Any]) -> None:
    """Raise `EventTitleSubjectMismatch` when the row would be internally contradictory."""
    if title_names_a_subject(title, entities):
        return
    raise EventTitleSubjectMismatch(event_id, title or "", subjects_of(entities))
