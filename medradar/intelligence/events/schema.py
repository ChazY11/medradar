"""The unified event protocol.

Founder directive §5 lists the minimum fields. Two rules in it are load-bearing and shaped the code here:

**Time is four different things.** When the deal happened, when it was disclosed, when we first saw it, and when we backfilled it. A backfilled
history that reads like today's news is a lie about latency, so `discovery_phase` carries `live` or `backfill` and `first_detected_at` is never
allowed to stand in for `event_date`.

**Importance and confidence are different axes.** A large deal reported only by a rumour is important and uncertain; a small deal in an audited
10-Q is unimportant and certain. Collapsing them into one score is how a "confidence 0.9" ends up attached to a number nobody verified.

Everything unknown is `None`, never a plausible default: `event_date_precision` says whether the date came from an explicit sentence or had to be
inferred, and `unknown` is a value, not a gap.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable

#: Event vocabulary. Adding one is a change to the shared contract with the analysis agent, not a local decision.
EVENT_TYPES = (
    "acquisition",          # 收购 / 合并 / 资产剥离
    "divestiture",
    "merger",
    "investment",           # 战略投资 / 融资
    "licensing",            # 技术授权 / 联合研发 / 商业合作
    "product_launch",
    "regulatory_approval",
    "safety_event",
    "clinical_trial",       # 启动 / 结果 / 失败 / 终止
    "patent",
    "research_breakthrough",
    "corporate_change",
    "other",
)

#: Deal states, in the order a deal normally passes through them. The difference between 已签署 and 已完成 is the whole point of a radar.
EVENT_STATUSES = ("rumored", "announced", "signed", "regulatory_review", "completed", "terminated", "unknown")

#: 顺序即优先级：先看最具体的措辞。实测「announced our entry into a definitive agreement」先命中 "announced" 就被标成 announced，
#: 但这句话明确说了已签署 definitive agreement——签约与"宣布要谈"是两件事，不能因为句子开头有个 announced 就降级。
_STATUS_ALIASES = {
    "definitive agreement": "signed",
    "entered into": "signed",
    "signed": "signed",
    "announced": "announced",
    "completed": "completed",
    "closed": "completed",
    "terminated": "terminated",
    "rumored": "rumored",
}


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class Entity:
    """One party in an event. `raw` is what the source said; `name` is what we resolved it to (possibly the same)."""

    name: str
    role: str                      # acquirer | target | partner | regulator | unknown
    raw: str = ""
    identifier: str | None = None  # CIK, ticker, 统一社会信用代码… when the source gives one
    resolved_by: str = "verbatim"  # verbatim | alias | mapping | unknown

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Evidence:
    """Where a fact came from, specifically enough to re-check it.

    `quote` is the sentence, not a summary: a reviewer must be able to paste it into the source and find it. `location` is the pointer inside the
    document (section heading, or the paragraph offset we matched at) so a long filing does not have to be read again.
    """

    url: str
    source_type: str               # sec_10q | sec_8k | company_ir | regulator | press | registry
    published_at: str | None = None
    quote: str = ""
    location: str = ""
    retrieved_at: str = field(default_factory=_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Event:
    """One thing that happened in the world, and what we know about it."""

    event_type: str
    title: str
    summary: str
    entities: list[Entity]
    evidence: list[Evidence]
    #: When the event happened (deal date), and how precisely we know it: `day` (explicit date in the source), `month`, `year`, or `unknown`.
    event_date: str | None = None
    event_date_precision: str = "unknown"
    #: When the source made it public. For a filing this is the filing date; for a press release, the release time.
    source_published_at: str | None = None
    first_detected_at: str = field(default_factory=_now)
    last_verified_at: str | None = None
    status: str = "unknown"
    technology_tags: list[str] = field(default_factory=list)
    regions: list[str] = field(default_factory=list)
    #: 0..1. How sure we are that the event is real, given the evidence. Independent of importance.
    confidence: float = 0.0
    #: 0..1. How much it would change a competitive picture if true. Independent of confidence.
    importance: float = 0.0
    #: live = we saw it as it was published; backfill = we went looking afterwards. Never mixed silently.
    discovery_phase: str = "live"
    related_events: list[str] = field(default_factory=list)
    #: Free-form, but must never hold a fact that belongs in a typed field above.
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.event_type not in EVENT_TYPES:
            raise ValueError(f"unknown event_type {self.event_type!r}")
        if self.status not in EVENT_STATUSES:
            raise ValueError(f"unknown status {self.status!r}")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be 0..1")
        if not 0.0 <= self.importance <= 1.0:
            raise ValueError("importance must be 0..1")

    @property
    def event_id(self) -> str:
        """Stable identity: the same deal found twice is the same id.

        Built from what makes two reports *the same event*: the type, the normalised parties, and the event date. Wording, source and language are
        deliberately excluded - ten outlets covering one deal is one event (directive §4).
        """
        parties = sorted(f"{e.role}:{_norm(e.name)}" for e in self.entities if e.role in ("acquirer", "target"))
        basis = "|".join([self.event_type, self.event_date or "unknown-date", *parties])
        return "ev_" + hashlib.sha256(basis.encode("utf-8")).hexdigest()[:24]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["event_id"] = self.event_id
        return data

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True)


def _norm(value: str) -> str:
    """Normalise a company name for identity purposes: case, punctuation, corporate suffixes."""
    import re

    text = re.sub(r"[^0-9a-z\u4e00-\u9fff ]+", " ", str(value or "").lower())
    parts = [p for p in text.split() if p]
    drop = {"inc", "inc.", "corp", "corp.", "corporation", "co", "co.", "ltd", "ltd.", "llc", "plc", "ag", "sa", "nv", "bv", "gmbh", "the"}
    while parts and parts[-1] in drop:
        parts.pop()
    return " ".join(parts)


def status_from_phrase(phrase: str) -> str:
    """Map the verb the source used to a deal state. Unknown stays unknown rather than defaulting to announced."""
    lowered = str(phrase or "").lower()
    for needle, status in _STATUS_ALIASES.items():
        if needle in lowered:
            return status
    return "unknown"


def dedupe(events: Iterable[Event]) -> list[Event]:
    """One event per identity, keeping the best-evidenced copy and merging its evidence.

    "Best" means: most evidence items, then highest confidence, then earliest `first_detected_at` - so a wire report of a deal does not replace the
    filing that proves it, and the record still shows the first time we saw the thing.
    """
    best: dict[str, Event] = {}
    for event in events:
        key = event.event_id
        current = best.get(key)
        if current is None:
            best[key] = event
            continue
        current.evidence.extend(event.evidence)
        if len(event.evidence) > len(current.evidence) or event.confidence > current.confidence:
            merged = event
            merged.evidence = current.evidence if len(current.evidence) >= len(event.evidence) else event.evidence
            merged.first_detected_at = min(current.first_detected_at, event.first_detected_at)
            best[key] = merged
        else:
            current.first_detected_at = min(current.first_detected_at, event.first_detected_at)
    return list(best.values())
