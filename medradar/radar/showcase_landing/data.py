"""Read-only, manifest-backed content for the commercial landing page.

No production database is opened and no network request is made. Public claims on
this page come from the compiled research library shipped with MedRadar.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..library_pages import TRACK_LABELS, load_manifest

STATIC_ROOT = Path(__file__).resolve().parent / "static"
FEATURED_IDS = ("B01", "A01", "D04", "E10")


@dataclass(frozen=True)
class LandingLinks:
    """Route targets supplied by the integrator; preview overrides them to production."""

    workbench: str = "/"
    library: str = "/library"
    case: str = "/library/B01"
    research_device: str = "/device?q=P230035"
    sources: str = "/sources"
    areas: str = "/areas"
    github: str = "https://github.com/ChazY11/medradar"
    vision: str = "https://github.com/ChazY11/medradar/blob/main/PRODUCT_VISION.md"
    research_source: str = "https://github.com/ChazY11/medradar/tree/main/research"
    case_api: str = "/showcase/api/case"


def _published(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        report for report in manifest.get("reports", [])
        if isinstance(report, dict) and str(report.get("status") or "published") != "draft"
    ]


def library_snapshot() -> dict[str, Any]:
    """Return actual publication counts and selected reports from the current manifest."""

    manifest = load_manifest()
    reports = _published(manifest)
    by_id = {str(report.get("id")): report for report in reports}
    featured = [by_id[report_id] for report_id in FEATURED_IDS if report_id in by_id]
    tracks = sorted({str(report.get("track")) for report in reports if report.get("track")})
    return {
        "schema": "medradar.showcase.library.v1",
        "generated_at": str(manifest.get("generated_at") or ""),
        "report_count": len(reports),
        "track_count": len(tracks),
        "tracks": [{"id": track, "label": TRACK_LABELS.get(track, track)} for track in tracks],
        "featured": [
            {
                "id": str(report.get("id") or ""),
                "title": str(report.get("title") or ""),
                "summary": str(report.get("summary") or ""),
                "track": str(report.get("track") or ""),
                "track_label": TRACK_LABELS.get(str(report.get("track") or ""), ""),
                "evidence_cutoff": str(report.get("evidence_cutoff") or ""),
                "published_at": str(report.get("published_at") or ""),
                "source_count": len(report.get("sources") or []),
                "reading_minutes": int(report.get("reading_minutes") or 0),
                "qc": report.get("qc") if isinstance(report.get("qc"), dict) else {},
            }
            for report in featured
        ],
    }


def _source(report: dict[str, Any], url_fragment: str) -> dict[str, str]:
    for source in report.get("sources") or []:
        if not isinstance(source, dict):
            continue
        if url_fragment in str(source.get("url") or ""):
            return {
                "title": str(source.get("title") or "公开来源"),
                "url": str(source.get("url") or ""),
                "publisher": str(source.get("publisher") or source.get("issuer") or ""),
                "source_type": str(source.get("source_type") or ""),
                "supports": str(source.get("supports") or ""),
                "accessed_at": str(source.get("accessed_at") or ""),
            }
    raise LookupError(f"B01 source not found: {url_fragment}")


def case_payload() -> dict[str, Any]:
    """Return the real FARAPULSE evidence path used by the page and case JSON API."""

    manifest = load_manifest()
    report = next((item for item in _published(manifest) if item.get("id") == "B01"), None)
    if report is None:
        return {
            "schema": "medradar.showcase.case.v1",
            "available": False,
            "generated_at": str(manifest.get("generated_at") or ""),
            "steps": [],
        }

    pma = _source(report, "cfpma/pma.cfm?id=P230030")
    ssed = _source(report, "P230030B.pdf")
    advent = _source(report, "pubmed.ncbi.nlm.nih.gov/37634148")
    registry = _source(report, "clinicaltrials.gov/study/NCT04612244")
    recall = _source(report, "cfres/res.cfm?id=214843")
    qc = report.get("qc") if isinstance(report.get("qc"), dict) else {}
    structural = str(qc.get("structural") or "pending").upper()
    qc_label = "已独立证据核验" if qc.get("evidence_verified") else f"结构 QA · {structural}，证据待核验"
    steps = [
        {
            "id": "object",
            "label": "研究对象",
            "index": "01",
            "eyebrow": "RESEARCH QUESTION",
            "title": "FARAPULSE 的壁垒，只是一根五瓣导管吗？",
            "body": "研究把对象锁定为 P230030 及其补充批准覆盖的完整系统：导管形态、脉冲剂量、心电记录与刺激接口、标测平台和制造验证一起进入分析，而不是停留在单一外形参数。",
            "note": "研究对象：Boston Scientific / Farapulse · FARAWAVE、FARASTAR、FARAPOINT",
            "sources": [pma],
        },
        {
            "id": "regulatory",
            "label": "监管原文",
            "index": "02",
            "eyebrow": "REGULATORY IDENTITY",
            "title": "先确认哪一个产品、哪一次批准、哪一种配置。",
            "body": "基础 PMA 与后续补充批准分开阅读。FDA SSED 用于核对系统组成、适应证与非临床依据；后续补充不被倒填进原始批准的证据边界。",
            "note": "核心监管身份：P230030 · 原始记录与 SSED 均可直接打开",
            "sources": [pma, ssed],
        },
        {
            "id": "clinical",
            "label": "临床研究",
            "index": "03",
            "eyebrow": "CLINICAL EVIDENCE",
            "title": "临床结论必须携带研究设计，而不只是两个百分比。",
            "body": "ADVENT 是多中心、随机、单盲、非劣效研究。报告把患者类型、复合终点、随访与检验意图一起保留，避免把一年阵发性房颤结果推广到所有患者、术式或 PFA 导管。",
            "note": "论文结论与 ClinicalTrials.gov 登记交叉阅读",
            "sources": [advent, registry],
        },
        {
            "id": "boundary",
            "label": "结论边界",
            "index": "04",
            "eyebrow": "BOUNDED CONCLUSION",
            "title": "支持非劣效，不支持“全面优效”。",
            "body": "ADVENT 支持特定人群与终点下的非劣效结论，不支持“所有 PFA 都优于热消融”。召回与 MAUDE 用于发现失效模式；没有完整暴露分母，就不把报告数写成不良事件发生率。",
            "note": "把已知、未知与研究者判断分开，是证据链的最后一环",
            "sources": [advent, recall],
        },
    ]
    return {
        "schema": "medradar.showcase.case.v1",
        "available": True,
        "generated_at": str(manifest.get("generated_at") or ""),
        "report": {
            "id": "B01",
            "title": str(report.get("title") or ""),
            "summary": str(report.get("summary") or ""),
            "evidence_cutoff": str(report.get("evidence_cutoff") or ""),
            "published_at": str(report.get("published_at") or ""),
            "version": str(report.get("version") or ""),
            "qc": qc,
            "qc_label": qc_label,
        },
        "source_count": len(report.get("sources") or []),
        "steps": steps,
    }
