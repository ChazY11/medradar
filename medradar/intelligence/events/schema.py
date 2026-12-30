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
    # Round 159: F 产业活动的第一条有效事件类型。一个联邦采购合同是**有日期、有双方、可复核**的官方记录，
    # 属于产业活动（谁在买、买什么、买多少），不属于 acquisition（那是企业之间的股权交易）。
    # 加在词表末尾而不是复用 `other`，因为 `other` 无法按类型检索，而 F 网络的全部意义就是能被检索。
    "procurement_award",
    "other",
)

#: Deal states, in the order a deal normally passes through them. The difference between 已签署 and 已完成 is the whole point of a radar.
EVENT_STATUSES = ("rumored", "announced", "signed", "regulatory_review", "completed", "terminated", "unknown")

#: 顺序即优先级：先看最具体的措辞。实测「announced our entry into a definitive agreement」先命中 "announced" 就被标成 announced，
#: 但这句话明确说了已签署 definitive agreement——签约与"宣布要谈"是两件事，不能因为句子开头有个 announced 就降级。
_STATUS_ALIASES = {
    # 「agreement to acquire」是签约，「acquired」是完成——同一个动词，两个状态，所以短语在前、词干在后。
    "agreement to acquire": "signed",
    "definitive agreement": "signed",
    "entered into": "signed",
    "signed": "signed",
    "announced": "announced",
    "acquired": "completed",
    "acquisition of": "completed",
    "completed": "completed",
    "closed": "completed",
    "terminated": "terminated",
    "rumored": "rumored",
}


def canonical_event_id(extra: Any) -> str:
    """Stable event identity keyed by an official source identifier when one exists."""
    if not isinstance(extra, dict):
        return ""
    def text(key: str) -> str:
        return str(extra.get(key) or "").strip().upper()
    k = text("k_number")
    pma = text("pma_number")
    recall = text("recall_number")
    res = text("res_event_number")
    nct = text("nct_id")
    accession = text("accession")
    notice = text("notice_id")
    announcement = text("announcement_id")
    project = text("project_num")
    if k:
        basis = "510k:" + k
    elif pma:
        supp = text("supplement_number")
        basis = "pma:" + pma + ("|S:" + supp if supp else "")
    elif recall:
        basis = "recall:" + recall
    elif res:
        basis = "recall_event:" + res
    elif nct:
        basis = "nct:" + nct
    elif accession:
        basis = "accession:" + accession
    elif notice:
        # MAT-005 (2026-12-29): MHRA FSN rows carry the official notice reference
        # in extra_json.notice_id. Without it canonical_event_id was empty and the
        # same manufacturer FSN could exist twice under old event-id schemes.
        basis = "notice:" + notice
    elif announcement:
        # CNINFO rows carry the exchange announcement id. Event.event_id already
        # includes it, but legacy rows created before that scheme cannot match the
        # new event_id. Keep the official id in the canonical identity so a
        # backfilled legacy row and a newly scanned row resolve to the same event.
        basis = "announcement:" + announcement
    elif project:
        # NIH RePORTER rows carry the official project/award number. It is already
        # part of Event.event_id; keeping it canonical lets legacy rows from an
        # earlier id scheme be recognized without merging different projects.
        basis = "nih_project:" + project
    else:
        return ""
    return "cev_" + hashlib.sha256(basis.encode("utf-8")).hexdigest()[:24]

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


#: 哪些角色**定义"同一件事"**。第 171 轮实测：这张表原来只有 acquirer/target（为并购案写的），
#: 而实际事件用的是 owner / supplier / buyer / manufacturer / subject —— 于是同一天的不同事件被塌成一条：
#: 专利 400 条观测只留下 250 条事件、Health Canada 3 条召回只剩 2 条。
#:
#: **为什么不放 regulator**：监管机构是同一条车道里所有事件的共同参与方，把它算进身份反而会把同日通告压成一条。
IDENTIFYING_ROLES = (
    "acquirer", "target",
    "owner", "subject", "supplier", "buyer", "counterparty",
    "manufacturer", "applicant", "assignee", "product", "notice", "contract", "patent",
)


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
        parties = sorted(f"{e.role}:{_norm(e.name)}" for e in self.entities if e.role in IDENTIFYING_ROLES)
        bits = [self.event_type, self.event_date or "unknown-date", *parties]
        # Explicit source identifiers distinguish same-day filings by the same applicant:
        # e.g. two 510(k) clearances for one company on one date must not merge into one event.
        extra = self.extra if isinstance(self.extra, dict) else {}
        for key in ("k_number", "pma_number", "supplement_number", "accession", "announcement_id",
                    "notice_id", "recall_number", "res_event_number", "nct_id", "project_num"):
            value = str(extra.get(key) or "").strip()
            if value:
                bits.append(f"{key}:{value.upper()}")
        basis = "|".join(bits)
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


#: 状态强度：同一笔交易从"传闻"走到"完成"，用这个排序判断哪条是当前状态。
_STATUS_RANK = {"rumored": 1, "announced": 2, "signed": 3, "regulatory_review": 4, "completed": 5, "terminated": 0, "unknown": 0}


def link_deal_states(events: Iterable[Event]) -> list[Event]:
    """把同一笔交易的不同阶段合成一条，并保留状态历史。

    指令 §4 要求识别「同一交易从传闻、正式宣布、签约、监管批准到完成交割的状态变化」。实测（round 112，波士顿科学）就撞上了这个问题：
    Scivita 在 2026-03-31 是**签约**，2026-08-24 是**完成**，两句话分别在两份申报里，抽取器各产一条事件——它们不是两笔交易。

    这里按「收购方 + 标的（归一化）」聚合，与日期无关：
    * 状态最强的那条作为**当前事件**（完成 > 监管审查 > 签约 > 宣布 > 传闻）；
    * 其余阶段进入 `related_events`，同时把全过程写进 `extra["status_history"]`（日期 + 状态 + 证据链接）。
    """
    groups: dict[tuple[str, str], list[Event]] = {}
    others: list[Event] = []
    for event in events:
        if event.event_type != "acquisition":
            others.append(event)
            continue
        acquirer = next((e for e in event.entities if e.role == "acquirer"), None)
        target = next((e for e in event.entities if e.role == "target"), None)
        if acquirer is None or target is None:
            others.append(event)
            continue
        # Round 119：按**归一化实体**聚合，而不是按字面名。英文申报写 "Scivita Medical Technology Co., Ltd."，
        # 中文报道写"新光维医疗"——那是同一家标的；不归一就会变成两条交易、两套状态、两次"发现"。
        # 注意：`event_id` 仍用字面名（改它会让库里已有事件的 id 漂移），归一只用在**聚合层**。
        from .entity_alias import canonical

        groups.setdefault((canonical(acquirer.name), canonical(target.name)), []).append(event)

    linked: list[Event] = []
    for stages in groups.values():
        stages.sort(key=lambda e: (e.event_date or ""))
        current = max(stages, key=lambda e: (_STATUS_RANK.get(e.status, 0), e.event_date or ""))
        history = [
            {"event_date": stage.event_date, "status": stage.status,
             "source": (stage.evidence[0].url if stage.evidence else ""),
             "event_id": stage.event_id}
            for stage in stages
        ]
        for stage in stages:
            if stage is current:
                continue
            current.evidence.extend(stage.evidence)
            if stage.event_id not in current.related_events:
                current.related_events.append(stage.event_id)
            current.first_detected_at = min(current.first_detected_at, stage.first_detected_at)
        current.extra["status_history"] = history
        # 有一句话就说过"完成"，比只有签约的传闻强；证据多的那条也更可信。
        if len(stages) > 1:
            current.confidence = round(min(0.95, current.confidence + 0.05), 2)
        linked.append(current)
    return linked + others


def dedupe(events: Iterable[Event]) -> list[Event]:
    """One event per identity, keeping the representative and merging unique evidence.

    Evidence identity is (url, location, quote): a repeated copy of the same proof
    adds no information, while another paragraph/quote or another source URL is a
    distinct proof and is retained. The first-seen timestamp is always the minimum
    across duplicates. On equal confidence the earlier candidate stays as the
    representative; a higher-confidence duplicate may supply the title/fields.
    """
    def unique_evidence(items: Iterable[Evidence]) -> list[Evidence]:
        unique: list[Evidence] = []
        seen: set[tuple[str, str, str]] = set()
        for item in items:
            marker = (str(item.url or ""), str(item.location or ""), str(item.quote or ""))
            if marker in seen:
                continue
            seen.add(marker)
            unique.append(item)
        return unique

    best: dict[str, Event] = {}
    for event in events:
        key = event.event_id
        current = best.get(key)
        if current is None:
            event.evidence = unique_evidence(event.evidence)
            best[key] = event
            continue
        merged_evidence = unique_evidence([*current.evidence, *event.evidence])
        first_seen = min(current.first_detected_at, event.first_detected_at)
        if event.confidence > current.confidence:
            event.evidence = merged_evidence
            event.first_detected_at = first_seen
            best[key] = event
        else:
            current.evidence = merged_evidence
            current.first_detected_at = first_seen
    return list(best.values())
