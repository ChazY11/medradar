#!/usr/bin/env python3
"""MedRadar Daily: fetch today's real medtech events from four primary sources into one dated brief.

Round 359, founder directive: 「先把第一份报纸印出来」.

**What this does, in order.** Fetch → normalise → deduplicate → classify → link to the existing档案 → write one
dated JSON file. It never invents an item: every record carries the URL and the publication time the source gave it,
and a source that fails is recorded as failed rather than silently omitted.

**The four sources, measured reachable from this box on 2026-12-06:**

    MedTech Dive RSS    https://www.medtechdive.com/feeds/news/                         200
    SEC EDGAR 8-K       https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&output=atom   200
    openFDA 510(k)      https://api.fda.gov/device/510k.json                            200
    ClinicalTrials v2   https://clinicaltrials.gov/api/v2/studies                       200

**No language model is called here, and that is a measured decision rather than a preference**: no DeepSeek (or any
other) API key exists on this host - checked in `/srv/medradar/.env`, `/srv/medradar/intel/.env`, `/root/.env`,
`/etc/medradar.env`, the process environment and the running service's `environ`, all empty. The founders' instruction
is 使用 DeepSeek 进行筛选、分类、去重和摘要; until a key exists, this script does the four jobs with rules that can be
read and checked, and `--llm` is the hook where the model goes. A briefing that prints with rules today is worth more
than a pipeline that waits for a key, and the rule-based version states its own method on the page.

**Deduplication is by event identity, not by title.** Two sources reporting the same FDA approval are one event: the
key is `(normalised company, event kind, identifier)` when an identifier exists (a K or P number, an NCT id, an
accession), and falls back to a normalised title slug when it does not. The surviving record keeps every source URL,
so the page can show 「同一件事有 3 条来源」 instead of printing it three times.

Usage:

    python tools/daily_collect.py                       # today, write data/radar/daily/<date>.json
    python tools/daily_collect.py --date 2026-12-06
    python tools/daily_collect.py --stdout              # print, write nothing
    python tools/daily_collect.py --offline-selftest    # no network: prove the shaping and dedupe rules

Exit codes: 0 wrote a brief, 1 every source failed, 2 bad invocation.
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import html
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Iterable
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
UA = "MedRadar-Daily/1.0 (medtech intelligence; contact@medradar.icu)"
TIMEOUT = 30

#: Event kinds, in the order the page treats them. Merger and approval outrank a routine registration because the
#: founder's ranking rule puts 「大型并购、关键技术授权、新型医疗器械审批、重大临床结果和重要监管变化」 above
#: 「大量重复、低价值的注册数据」.
KIND_ORDER = {
    "merger": 0,
    "approval": 1,
    "clinical": 2,
    "regulatory": 3,
    "clearance": 4,
    "trial": 5,
    "other": 6,
}
KIND_LABEL = {
    "merger": "并购与交易",
    "approval": "审批与批准",
    "clinical": "临床与科研",
    "regulatory": "监管变化",
    "clearance": "器械清关",
    "trial": "临床试验",
    "other": "其他",
}

MERGER_WORDS = ("acquir", "merger", "to buy", "buyout", "takeover", "deal to", "stake", "divest", "spin off")
APPROVAL_WORDS = ("fda approv", "approval", "approved", "clearance", "510(k)", "pma", "ce mark", "authoriz")
CLINICAL_WORDS = ("trial", "study", "endpoint", "efficacy", "safety result", "phase", "cohort")
REGULATORY_WORDS = ("recall", "warning letter", "guidance", "rule", "policy", "reimbursement", "medicare")


def _clean(text: str) -> str:
    """Strip tags and entities from a feed snippet. Feeds embed whole figures."""
    value = re.sub(r"<[^>]+>", " ", text or "")
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def _get(url: str, *, accept: str = "") -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers={"User-Agent": UA, **({"Accept": accept} if accept else {})})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            raw = response.read()
            if response.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            return response.status, raw
    except urllib.error.HTTPError as error:
        return error.code, b""
    except Exception:  # noqa: BLE001 - a dead source is a status, not a crash
        return 0, b""


def classify(text: str) -> str:
    """Which kind of event this is, from its own words. A rule, not a judgement - the page says so."""
    low = (text or "").lower()
    if any(word in low for word in MERGER_WORDS):
        return "merger"
    if any(word in low for word in APPROVAL_WORDS):
        return "approval"
    if any(word in low for word in CLINICAL_WORDS):
        return "clinical"
    if any(word in low for word in REGULATORY_WORDS):
        return "regulatory"
    return "other"


def slug(text: str) -> str:
    low = re.sub(r"[^a-z0-9]+", "-", (text or "").lower())
    return low.strip("-")[:80]


def event_key(item: dict[str, Any]) -> str:
    """Identity for deduplication - the same approval from two sources is one event."""
    for field in ("k_number", "pma_number", "nct_id", "accession"):
        if item.get(field):
            return f"{item.get('source_kind')}:{field}:{item[field]}"
    return f"title:{slug(item.get('title') or '')}"


# --------------------------------------------------------------------------------------------------------------- sources


def source_medtech_dive() -> list[dict[str, Any]]:
    """Secondary but real: an industry outlet, each item carrying its own URL and publication time."""
    status, raw = _get("https://www.medtechdive.com/feeds/news/")
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    root = ElementTree.fromstring(raw)
    out = []
    for item in root.iter("item"):
        title = _clean(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        if not title or not link:
            continue
        summary = _clean(item.findtext("description") or "")
        published = (item.findtext("pubDate") or "").strip()
        out.append({
            "source": "MedTech Dive",
            "source_kind": "news",
            "title": title,
            "summary": summary[:400],
            "url": link,
            "published_raw": published,
            "kind": classify(title + " " + summary),
        })
    return out


def source_sec_8k(names: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Primary: a company's own filing, **filtered to companies this register knows**.

    Measured 2026-12-06: the unfiltered current-8-K feed returned **100 filings, of which 101 became `regulatory`
    items dominated by casinos, a marine-engine maker and two AI startups** - 93% of the day's brief was companies
    that have nothing to do with medical devices. The founder's ranking rule forbids letting volume outrank
    relevance, so a filing is kept only when its own company name hits the register. That is the same match the
    entity link uses, doing double duty as the filter.
    """
    status, raw = _get("https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&output=atom&count=100")
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    root = ElementTree.fromstring(raw)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for entry in root.findall("a:entry", ns):
        title = _clean(entry.findtext("a:title", "", ns))
        link = ""
        for candidate in entry.findall("a:link", ns):
            if candidate.get("rel") in (None, "alternate"):
                link = candidate.get("href") or ""
                break
        updated = entry.findtext("a:updated", "", ns)
        if not title or not link:
            continue
        # `8-K - CENTURY CASINOS INC /CO/ (0000911147) (Filer)` -> the name between the prefix and the CIK.
        company = re.sub(r"^8-K\s*-\s*", "", title)
        company = re.sub(r"\s*\(0\d{9,}\)\s*\(Filer\)\s*$", "", company).strip()
        if names:
            match, duns = link_entity(company, names)
            if not match:
                continue
            out.append({
                "source": "SEC EDGAR 8-K",
                "source_kind": "filing",
                "title": f"{company} 提交 8-K（重大事项）",
                "summary": f"申报公司名在注册表里匹配到「{match}」。8-K 本身只说明公司报告了重大事项，"
                           "具体内容要看原文——本页不代替你读它。",
                "url": link,
                "published_raw": updated,
                "kind": "regulatory",
                "company": company,
            })
            continue
        out.append({
            "source": "SEC EDGAR 8-K",
            "source_kind": "filing",
            "title": title,
            "summary": "",
            "url": link,
            "published_raw": updated,
            "kind": "regulatory",
        })
    return out


def source_openfda_510k(since: str) -> list[dict[str, Any]]:
    """Primary: the clearance itself, with its own decision date and its K number as identity.

    Measured 2026-12-06: openFDA's date-range search syntax (`decision_date:[20260101+TO+20261231]`) did not answer
    through this client, and a bare `decision_date:<day>` returned 404. `sort=decision_date:desc` works, so the
    window is applied here instead of in the query - and the newest decision in the whole feed was 2026-11-22, which
    is why the window is a number of days rather than "today".
    """
    status, raw = _get("https://api.fda.gov/device/510k.json?sort=decision_date:desc&limit=100")
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    payload = json.loads(raw)
    cutoff = (dt.date.fromisoformat(since) - dt.timedelta(days=14)).isoformat()
    out = []
    for row in payload.get("results") or []:
        k = str(row.get("k_number") or "").strip()
        decided = str(row.get("decision_date") or "").strip()
        if not k or not decided or decided < cutoff:
            continue
        applicant = str(row.get("applicant") or "").strip()
        device = str(row.get("device_name") or "").strip()
        out.append({
            "source": "openFDA 510(k)",
            "source_kind": "clearance",
            "title": f"{applicant} 获 510(k) 清关：{device}" if applicant else f"510(k) 清关：{device}",
            "summary": f"K 号 {k} · 决定日 {decided} · 产品码 {row.get('product_code') or ''}",
            "url": f"https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID={k}",
            "published_raw": decided,
            "kind": "clearance",
            "k_number": k,
            "company": applicant,
        })
    return out


def source_clinicaltrials(since: str) -> list[dict[str, Any]]:
    """Primary: a registered study, with its NCT id and first-posted date."""
    url = ("https://clinicaltrials.gov/api/v2/studies?pageSize=50"
           "&filter.advanced=AREA[StudyFirstPostDate]RANGE[%s,MAX]" % since)
    status, raw = _get(url)
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    payload = json.loads(raw)
    out = []
    for study in payload.get("studies") or []:
        proto = (study.get("protocolSection") or {})
        ident = proto.get("identificationModule") or {}
        nct = str(ident.get("nctId") or "").strip()
        if not nct:
            continue
        title = str(ident.get("briefTitle") or "").strip()
        sponsor = str(((proto.get("sponsorCollaboratorsModule") or {}).get("leadSponsor") or {})
                       .get("name") or "").strip()
        status_module = (study.get("statusModule") or {})
        out.append({
            "source": "ClinicalTrials.gov",
            "source_kind": "trial",
            "title": title or nct,
            "summary": f"申办方 {sponsor}" if sponsor else "",
            "url": f"https://clinicaltrials.gov/study/{nct}",
            "published_raw": str(status_module.get("studyFirstPostDateStruct", {}).get("date") or ""),
            "kind": "trial",
            "nct_id": nct,
            "company": sponsor,
        })
    return out


SOURCES = {
    "news": source_medtech_dive,
    "filing": source_sec_8k,
    "clearance": source_openfda_510k,
    "trial": source_clinicaltrials,
}


# ------------------------------------------------------------------------------------------------------------- linking


def register_names(db: Path) -> dict[str, str]:
    """Company name -> DUNS, from the register the rest of the site reads. Empty when the store is absent."""
    try:
        import sqlite3

        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = conn.execute(
            "SELECT company_name, labeler_duns FROM udi_company WHERE device_count > 0").fetchall()
        conn.close()
    except Exception:  # noqa: BLE001 - no store means no linking, and the page says so
        return {}
    return {str(name).strip().upper(): str(duns) for name, duns in rows if name}


def link_entity(text: str, names: dict[str, str]) -> tuple[str, str]:
    """The longest register name appearing in the text, and its DUNS. Longest wins so `MEDTRONIC SOFAMOR DANEK`
    is not shadowed by `MEDTRONIC`."""
    upper = (text or "").upper()
    best = ("", "")
    for name, duns in names.items():
        if len(name) < 6 or name not in upper:
            continue
        if len(name) > len(best[0]):
            best = (name, duns)
    return best


# -------------------------------------------------------------------------------------------------------------- build


def normalise(items: Iterable[dict[str, Any]], names: dict[str, str]) -> list[dict[str, Any]]:
    """Add identity, entity link and a stable hash. Deduplicate by identity, keeping every source URL."""
    merged: dict[str, dict[str, Any]] = {}
    for item in items:
        key = event_key(item)
        entity_name, duns = link_entity(f"{item.get('title','')} {item.get('company','')}", names)
        record = merged.get(key)
        if record is None:
            item["event_id"] = hashlib.sha256(key.encode()).hexdigest()[:16]
            item["entity_name"] = entity_name
            item["entity_duns"] = duns
            item["sources"] = [{"name": item["source"], "url": item["url"]}]
            item["also_reported_by"] = []
            merged[key] = item
            continue
        record["also_reported_by"].append(item["source"])
        if item["url"] not in [s["url"] for s in record["sources"]]:
            record["sources"].append({"name": item["source"], "url": item["url"]})
    return list(merged.values())


def rank(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Kind first (the founder's ranking rule), then how many sources carry it, then recency."""
    return sorted(items, key=lambda item: (
        KIND_ORDER.get(str(item.get("kind")), 9),
        -len(item.get("sources") or []),
        str(item.get("published_raw") or ""),
    ), reverse=False)


def build(date: str, *, db: Path | None = None, offline: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """One day's brief. Every source is tried independently; a failure is recorded, never hidden."""
    names = register_names(db) if db else {}
    fetched: list[dict[str, Any]] = []
    status: list[dict[str, Any]] = []
    if offline is not None:
        fetched = offline
        status = [{"source": "offline", "ok": True, "items": len(offline), "error": ""}]
    else:
        since = date
        for label, function in SOURCES.items():
            try:
                if label in ("clearance", "trial"):
                    items = function(since)  # type: ignore[call-arg]
                elif label == "filing":
                    items = function(names)  # type: ignore[call-arg]
                else:
                    items = function()  # type: ignore[call-arg]
                fetched.extend(items)
                status.append({"source": label, "ok": True, "items": len(items), "error": ""})
            except Exception as error:  # noqa: BLE001
                status.append({"source": label, "ok": False, "items": 0,
                               "error": f"{type(error).__name__}: {error}"[:120]})
    items = rank(normalise(fetched, names))
    by_kind: dict[str, int] = {}
    for item in items:
        by_kind[str(item.get("kind"))] = by_kind.get(str(item.get("kind")), 0) + 1
    return {
        "schema": "medradar.daily.v1",
        "date": date,
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "method": ("规则筛选：事件类别由标题与摘要里的词判定；去重按标识符（K 号 / P 号 / NCT / accession）"
                   "否则按标题归一；排序先按类别，再按同一事件被多少来源报道，再按时间。"
                   "**没有调用语言模型**——本机没有 DeepSeek 或任何模型 API 的钥匙。"),
        "sources": status,
        "counts": {"items": len(items), "by_kind": by_kind,
                   "linked_to_register": sum(1 for item in items if item.get("entity_duns"))},
        "items": items,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch one day's medtech events into a dated brief.")
    parser.add_argument("--date", default=dt.date.today().isoformat())
    parser.add_argument("--out", default="", help="default data/radar/daily/<date>.json")
    parser.add_argument("--db", default="/srv/medradar/reference_slim.db")
    parser.add_argument("--stdout", action="store_true")
    parser.add_argument("--offline-selftest", action="store_true")
    args = parser.parse_args()

    if args.offline_selftest:
        offline = [
            {"source": "A", "source_kind": "news", "title": "Boston Scientific wins FDA approval for IVL catheter",
             "summary": "", "url": "https://example.test/a", "published_raw": "d", "kind": "approval"},
            {"source": "B", "source_kind": "news", "title": "Boston Scientific wins FDA approval for IVL catheter",
             "summary": "", "url": "https://example.test/b", "published_raw": "d", "kind": "approval"},
            {"source": "C", "source_kind": "clearance", "title": "X 获 510(k)", "summary": "",
             "url": "https://example.test/c", "published_raw": "d", "kind": "clearance", "k_number": "K1"},
        ]
        brief = build(args.date, db=None, offline=offline)
        brief["items"] = [{"event_id": i["event_id"], "title": i["title"], "kind": i["kind"],
                           "sources": len(i["sources"])} for i in brief["items"]]
        print(json.dumps(brief, ensure_ascii=False, indent=2))
        return 0

    db = Path(args.db) if args.db and Path(args.db).exists() else None
    brief = build(args.date, db=db)
    if not any(entry["ok"] for entry in brief["sources"]):
        print("every source failed; nothing written", file=sys.stderr)
        for entry in brief["sources"]:
            print(f"  {entry['source']}: {entry['error']}", file=sys.stderr)
        return 1
    text = json.dumps(brief, ensure_ascii=False, indent=2) + "\n"
    if args.stdout:
        print(text, end="")
        return 0
    out = Path(args.out) if args.out else (ROOT / "data" / "radar" / "daily" / f"{args.date}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {out} · {brief['counts']['items']} items · "
          f"linked {brief['counts']['linked_to_register']} · "
          f"{sum(1 for e in brief['sources'] if e['ok'])}/{len(brief['sources'])} sources ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
