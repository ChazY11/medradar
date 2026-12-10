"""研发方向（specialty）与它们的查询词：L5 的第一层，先把「哪些变化与这个方向有关」变成可测量的判断。

**为什么不是用 tag。** 生产实测 2026-12-11：`intel_event` 1,938 行，其中
**带 `technology_tags` 的 0 行**——标签这一层从来没有被填充过。所以「按领域订阅」不能建立在标签上，
只能建立在一个**具名的词表**上，并且这个词表必须写在代码里、可被复核、可被替换。

**为什么要把词表写出来而不是藏在 SQL 里。** 领域相关性是这份产品的核心判断，一个读者有权知道你用什么词
判定「这条与患者监护有关」。页面与导出都会引用 `Specialty.words`，词表因此不能是隐式的 LIKE 串。

**这一层能做到什么、做不到什么。** 它能做到：把一个方向的变化从 1,938 条事件里挑出来，并给出每条的来源与日期。
它做不到：判断这条变化对该方向**是否重要**（那需要工程判断与临床背景）。所以输出里每条都带原文标题，
且**不评分、不排序成"重要"**——排序只用事件自身的 importance 与日期，那是事件层的属性，不是我们对研发价值的判断。

**首个版本是粗筛，精度要人量。** 词表只按标题匹配，因为标题是事件抽取器保留下来的最短可信文本；
正文摘要里的词不进判定，避免「提到监护仪」被当成「监护仪产品变化」。精度用抽样人工核，见
`docs/radar/SPECIALTY_MATCHING.md`。
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class Specialty:
    key: str
    label: str
    question: str
    words: tuple[str, ...]
    rationale: str
    #: Words that make a hit wrong even though a `words` entry matched. Measured, not imagined - see the module
    #: docstring: `monitoring` also names glucose meters, and `valve` also names bag-valve-masks.
    exclude: tuple[str, ...] = ()

    def pattern(self) -> re.Pattern[str]:
        """Word-boundary match, case-insensitive, with the plural/derivative forms spelled out in `words`."""
        return re.compile(r"(?<![A-Za-z])(" + "|".join(re.escape(word) for word in self.words) + r")(?![A-Za-z])",
                          re.IGNORECASE)


SPECIALTIES: tuple[Specialty, ...] = (
    Specialty(
        key="patient_monitoring",
        label="患者监护",
        question="监护仪、传感器、心电算法与生理信号处理的研发人员，这周有什么值得看的？",
        words=("patient monitor", "monitor", "monitoring", "telemetry", "vital sign", "vital signs",
               "SpO2", "oximet", "ECG", "EKG", "arrhythmia", "capnograph", "capnometry",
               "blood pressure cuff", "NIBP", "central station", "pulse oximeter", "wearable sensor"),
        rationale=("监护类事件的标题通常直接写设备类别（monitor / telemetry / oximeter）或参数名"
                   "（SpO2 / ECG / NIBP）；算法类事件写 arrhythmia / vital sign。"
                   "排除项来自实测：血糖自测与连续血糖监测用的是同一个 monitoring 词，而它们属于 IVD。"),
        exclude=("glucose", "CGM", "HbA1c", "self monitoring", "blood glucose", "glucometer",
                 "tremor", "smartphone"),
    ),
    Specialty(
        key="respiratory_anesthesia",
        label="呼吸与麻醉",
        question="通气算法、气路设计与麻醉安全的研发人员，这周有什么值得看的？",
        words=("ventilator", "ventilation", "anesthesia", "anaesthesia", "anesthetic", "respirator",
               "CPAP", "BiPAP", "HFNC", "high flow nasal", "endotracheal", "intubation", "airway",
               "breathing circuit", "oxygen therapy", "nebulizer", "gas module", "capnometer"),
        rationale=("呼吸与麻醉事件的标题集中在通气模式（ventilator/CPAP/HFNC）、气道操作（intubation/airway）"
                   "与麻醉机（anesthesia machine）；气路与气体模块通常以 gas module / breathing circuit 出现。"),
    ),
    Specialty(
        key="cardiovascular",
        label="心血管介入",
        question="导管、能量平台、介入材料与治疗技术的研发人员，这周有什么值得看的？",
        words=("catheter", "stent", "ablation", "TAVR", "TMVR", "transcatheter", "pacemaker",
               "defibrillator", "ICD", "CRT-D", "heart valve", "valve replacement", "valve-in-valve",
               "guidewire", "balloon", "atherectomy",
               "vascular closure", "electrophysiology", "EP mapping", "cardiac rhythm"),
        rationale=("介入事件以器械类别命名（catheter/stent/heart valve/guidewire），电生理以 ablation / EP / mapping 出现，"
                   "心律以 pacemaker / ICD / CRT 出现。裸 valve 会被 bag-valve-mask 命中，故只留心脏瓣膜的说法，"
                   "并排除 BVM 与 resuscitator（实测 2026-12-11，见模块文档）。"),
        exclude=("bag-valve-mask", "BVM", "resuscitator", "bag valve mask"),
    ),
)

BY_KEY: dict[str, Specialty] = {specialty.key: specialty for specialty in SPECIALTIES}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _ro(path: str | Path) -> sqlite3.Connection:
    handle = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    handle.row_factory = sqlite3.Row
    return handle


def matches(title: str | None, specialty: Specialty) -> list[str]:
    """The words this title actually matched. Returning them is what makes the judgement reviewable."""
    if not title:
        return []
    if specialty.exclude:
        lowered = title.lower()
        for word in specialty.exclude:
            if word.lower() in lowered:
                return []
    pattern = specialty.pattern()
    found = pattern.findall(title)
    # `findall` with one group returns the group; keep the original spelling and drop duplicates case-insensitively.
    seen: dict[str, str] = {}
    for word in found:
        seen.setdefault(word.lower(), word)
    return sorted(seen.values(), key=str.lower)


@dataclass
class Digest:
    specialty: Specialty
    window_days: int
    items: list[dict[str, Any]] = field(default_factory=list)
    scanned: int = 0

    @property
    def count(self) -> int:
        return len(self.items)

    def by_type(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for item in self.items:
            counts[item["event_type"]] = counts.get(item["event_type"], 0) + 1
        return dict(sorted(counts.items(), key=lambda kv: -kv[1]))

    def as_dict(self) -> dict[str, Any]:
        return {"specialty": self.specialty.key, "label": self.specialty.label,
                "question": self.specialty.question, "window_days": self.window_days,
                "scanned": self.scanned, "matched": self.count, "by_type": self.by_type(),
                "items": self.items, "words": list(self.specialty.words),
                "note": ("按标题词表粗筛；没有重要性评分。空列表的意思是「这个窗口里没有匹配到」，"
                         "不是「这个方向没有变化」。")}


def digest(radar_db: str | Path, specialty: Specialty, *, days: int = 7,
           limit: int = 40) -> Digest:
    """Match the event ledger's titles against one specialty's words, inside a window."""
    since = (_now() - timedelta(days=int(days))).isoformat(timespec="seconds")
    connection = _ro(radar_db)
    try:
        rows = connection.execute(
            "SELECT event_id, event_type, title, event_date, first_detected_at, source_id,"
            " importance, confidence, evidence_json FROM intel_event"
            " WHERE COALESCE(event_date, first_detected_at) >= ?"
            " ORDER BY importance DESC, COALESCE(event_date, first_detected_at) DESC",
            (since,)).fetchall()
    finally:
        connection.close()

    result = Digest(specialty=specialty, window_days=int(days), scanned=len(rows))
    for row in rows:
        hit = matches(row["title"], specialty)
        if not hit:
            continue
        evidence = []
        try:
            evidence = [item.get("url") for item in json.loads(row["evidence_json"] or "[]")][:3]
        except (TypeError, ValueError):
            evidence = []
        result.items.append({"event_id": row["event_id"], "event_type": row["event_type"],
                             "title": row["title"], "date": row["event_date"],
                             "detected_at": row["first_detected_at"], "source_id": row["source_id"],
                             "importance": row["importance"], "matched_words": hit,
                             "evidence": [url for url in evidence if url]})
        if len(result.items) >= limit:
            break
    return result


def digests(radar_db: str | Path, *, days: int = 7, limit: int = 40,
            keys: Iterable[str] | None = None) -> list[Digest]:
    chosen = [BY_KEY[key] for key in keys] if keys else list(SPECIALTIES)
    return [digest(radar_db, specialty, days=days, limit=limit) for specialty in chosen]
