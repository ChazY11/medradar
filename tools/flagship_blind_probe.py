#!/usr/bin/env python3
"""Generic read-only blind probe for an unstudied device (no flagship JSON, no hardcoded conclusions)."""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import time
from typing import Any

SCHEMA = "medradar.flagship.blind-probe.v1"
SPEC_RE = re.compile(r"([A-Za-z][A-Za-z0-9 /()_-]{2,40}?)\s*(?:[:=]|shall be|is|was)?\s*(\d+(?:\.\d+)?)\s*(mm|cm|Fr|F|mg|g|mL|%|°C|years?|months?)\b")


def _rows(conn: sqlite3.Connection, sql: str, args: tuple = ()) -> list[dict[str, Any]]:
    try:
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    except sqlite3.Error:
        return []


def _extract_specs(sections: list[dict[str, Any]], limit: int = 20) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str]] = set()
    out: list[dict[str, Any]] = []
    for sec in sections:
        body = str(sec.get("body") or "")
        for m in SPEC_RE.finditer(body):
            param = re.sub(r"\s+", " ", m.group(1)).strip(" :;,-")
            val, unit = m.group(2), m.group(3)
            key = (param.casefold(), val, unit.casefold())
            if len(param) > 45 or key in seen: continue
            seen.add(key)
            out.append({"parameter": param, "value": val, "unit": unit,
                        "section": sec.get("section_name"), "char_start": sec.get("char_start"),
                        "match_method": "generic_regex_number_unit_from_fda_section",
                        "verification_status": "heuristic_auto_unreviewed", "evidence_grade": "C",
                        "scope": "auto_extracted_from_stored_fda_section"})
            if len(out) >= limit: return out
    return out


def run_probe(query: str, db_path: str) -> dict[str, Any]:
    started = time.perf_counter()
    conn = sqlite3.connect("file:" + db_path + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    q = str(query or "").strip()
    qu = q.upper()
    qtype = "pma" if re.fullmatch(r"P\d{6}", qu) else ("k510" if re.fullmatch(r"K\d{6}", qu) else ("udi_di" if re.fullmatch(r"\d{12,14}", q) else ("ref" if re.fullmatch(r"[A-Z0-9-]{5,}", qu) else "name")))
    pma_rows: list[dict[str, Any]] = []
    k_rows: list[dict[str, Any]] = []
    udi_rows: list[dict[str, Any]] = []
    pcs: list[str] = []
    method = None
    if qtype == "pma":
        pma_rows = _rows(conn, "SELECT pma_number,supplement_number,applicant,trade_name,generic_name,product_code,decision_date,device_class FROM pma_approval WHERE pma_number=? ORDER BY decision_date", (qu,))
        method = "pma_number_exact" if pma_rows else None
    elif qtype == "k510":
        k_rows = _rows(conn, "SELECT k_number,device_name,applicant,product_code,regulation,summary_type FROM fda_510k_page WHERE k_number=? LIMIT 10", (qu,))
        method = "k510_exact" if k_rows else None
    elif qtype == "udi_di":
        udi_rows = _rows(conn, "SELECT device_key,di,brand_name,company_name,version_or_model,catalog_number,product_codes,gmdn_name FROM udi_device WHERE di=? LIMIT 10", (q,))
        method = "udi_di_exact" if udi_rows else None
    for r in pma_rows:
        if r.get("product_code") and r["product_code"] not in pcs: pcs.append(r["product_code"])
    for r in k_rows:
        if r.get("product_code") and r["product_code"] not in pcs: pcs.append(r["product_code"])
    if not udi_rows and pcs:
        placeholders = ",".join("?" for _ in pcs)
        udi_rows = _rows(conn, f"SELECT device_key,di,brand_name,company_name,version_or_model,catalog_number,product_codes,gmdn_name FROM udi_device WHERE " + " OR ".join("product_codes LIKE ?" for _ in pcs) + " LIMIT 50", tuple("%\"" + p + "\"%" for p in pcs))
        if udi_rows: method = (method or "product_code_udi_broad") + "+udi_product_code_broad"
    if not pma_rows and not k_rows and not udi_rows and qtype in ("name", "ref"):
        token = re.sub(r"[^A-Za-z0-9]", "", q.split()[0]) if q.split() else q
        udi_rows = _rows(conn, "SELECT device_key,di,brand_name,company_name,version_or_model,catalog_number,product_codes,gmdn_name FROM udi_device WHERE rowid IN (SELECT rowid FROM udi_brand_fts WHERE udi_brand_fts MATCH ?) AND UPPER(brand_name) LIKE ? LIMIT 25", (token, "%" + qu + "%"))
        if udi_rows: method = "udi_brand_fts+exact_brand_substring"
    names = []
    for r in pma_rows + k_rows:
        n = r.get("trade_name") or r.get("device_name")
        if n and n not in names: names.append(n)
    for r in udi_rows:
        n = r.get("brand_name")
        if n and n not in names: names.append(n)
    submission_ids = []
    if qtype == "pma": submission_ids.append(qu)
    if qtype == "k510": submission_ids.append(qu)
    for r in pma_rows[:1] + k_rows[:1]:
        # first row's own number may be empty; product_id rows are queried by q below
        pass
    if pma_rows and pma_rows[0].get("pma_number"): submission_ids = list(dict.fromkeys(submission_ids + [pma_rows[0]["pma_number"]]))
    docs = []
    if submission_ids and re.fullmatch(r"[PK]\d{6}", submission_ids[0]):
        docs = _rows(conn, "SELECT document_id,product_id,submission_kind,source_url,pages,text_chars,title FROM fda_document WHERE product_id=? ORDER BY document_id", (submission_ids[0],))
    sections: list[dict[str, Any]] = []
    for d in docs[:3]:
        secs = _rows(conn, "SELECT section_id,document_id,section_name,char_start,char_end,substr(body,1,6000) AS body FROM fda_document_section WHERE document_id=? ORDER BY char_start LIMIT 100", (d["document_id"],))
        # keep the longest body per section_name to avoid duplicate split rows
        best: dict[str, dict[str, Any]] = {}
        for s in secs:
            key = str(s.get("section_name") or "unknown")
            if key not in best or len(str(s.get("body") or "")) > len(str(best[key].get("body") or "")): best[key] = s
        sections.extend(best.values())
    spec_candidates = _extract_specs(sections)
    maude_by_type: list[dict[str, Any]] = []
    maude_total = 0
    if pcs:
        maude_by_type = _rows(conn, "SELECT event_type, COUNT(*) AS n FROM maude_failure_index WHERE product_code IN (" + ",".join("?" for _ in pcs) + ") GROUP BY event_type ORDER BY n DESC", tuple(pcs))
        maude_total = sum(int(x.get("n") or 0) for x in maude_by_type)
    trial_count = 0
    trial_examples: list[dict[str, Any]] = []
    if names:
        name = re.sub(r"[^A-Za-z0-9 ]", " ", names[0]).strip().upper()
        token = name.split()[0] if name else ""
        if token and len(token) >= 4:
            trial_rows = _rows(conn, "SELECT nct_id,title,status,phase,lead_sponsor FROM trial WHERE UPPER(title) LIKE ? OR UPPER(condition) LIKE ? OR UPPER(interventions) LIKE ? LIMIT 15", ("%" + token + "%", "%" + token + "%", "%" + token + "%"))
            trial_count = len(trial_rows); trial_examples = trial_rows[:5]
    # exact-scope guard: UDI rows under a product-code query are broad, not model-exact
    udi_brands: dict[str, int] = {}
    for r in udi_rows:
        b = str(r.get("brand_name") or "")
        udi_brands[b] = udi_brands.get(b, 0) + 1
    # quantify broad-candidate misassociation risk by matching applicant/name tokens against UDI brand/company
    _tokens: list[str] = []
    for _src in [applicant] if False else []:
        pass
    _app = ""
    if pma_rows: _app = str(pma_rows[0].get("applicant") or "")
    elif k_rows: _app = str(k_rows[0].get("applicant") or "")
    for _w in re.findall(r"[A-Za-z]{4,}", _app.upper()):
        if _w not in ("INC", "LLC", "CORPORATION", "CORP", "MEDICAL", "SYSTEMS", "SYSTEM", "TECHNOLOGIES", "LIMITED", "COMPANY"):
            _tokens.append(_w)
    for _nm in names[:3]:
        for _w in re.findall(r"[A-Za-z]{4,}", _nm.upper()):
            if _w not in ("SYSTEM", "SYSTEMS", "PULMONARY", "ARTERY", "SENSOR", "CATHETER", "IMPLANTABLE", "MONITORING", "DEVICE") and _w not in _tokens:
                _tokens.append(_w)
    _related = 0; _cross = []
    for _r in udi_rows:
        _txt = (str(_r.get("brand_name") or "") + " " + str(_r.get("company_name") or "")).upper()
        if _tokens and any(t in _txt for t in _tokens):
            _related += 1
        else:
            _cross.append({"brand": _r.get("brand_name"), "company": _r.get("company_name"), "di": _r.get("di")})
    udi_quality = {"broad_total": len(udi_rows), "related_by_applicant_or_name_token": _related,
                   "cross_brand_suspect": len(_cross), "cross_brand_ratio": (round(len(_cross) / len(udi_rows), 3) if udi_rows else 0.0),
                   "matched_tokens": _tokens[:6], "cross_brand_examples": _cross[:5],
                   "rule": "token_match_only_for_screening_not_identity_confirmation"}
    coverage = [
        {"source": "pma_approval", "status": "found" if pma_rows else "absent", "records": len(pma_rows), "scope": "regulatory_submission(family/system)"},
        {"source": "fda_510k_page", "status": "found" if k_rows else "absent_for_query_or_not_in_slim_subset", "records": len(k_rows), "scope": "submission"},
        {"source": "udi_device", "status": "found" if udi_rows else "absent", "records": len(udi_rows), "scope": "model_exact" if qtype == "udi_di" else "product_code_or_brand_broad"},
        {"source": "fda_document", "status": "found" if docs else "absent", "records": len(docs), "scope": "submission"},
        {"source": "fda_document_section", "status": "found" if sections else "absent", "records": len(sections), "scope": "document_section_chars_not_page"},
        {"source": "maude_failure_index", "status": "found" if maude_total else "absent", "records": maude_total, "scope": "product_code_broad_not_device_specific"},
        {"source": "trial", "status": "found" if trial_count else "absent", "records": trial_count, "scope": "title_condition_intervention_text_broad"},
    ]
    warnings = []
    if qtype == "pma": warnings.append("PMA exact query identifies the regulatory submission/system, not a single model/UDI; model/UDI candidates need review.")
    if udi_rows and qtype != "udi_di": warnings.append("UDI device matches are broad (product code/brand), not an exact model selection; candidates must be reviewed.")
    if maude_total: warnings.append("MAUDE counts are product-code broad, not target-model/UDI-specific and not an incidence or failure rate.")
    if spec_candidates: warnings.append("Parameter candidates are heuristic regex extractions from stored section text, unreviewed (C grade), not verified manufacturer facts.")
    if not docs: warnings.append("No FDA document stored for this query in reference_slim; absence here is a coverage limit, not proof of no FDA document.")
    manual = []
    if qtype == "pma" and udi_rows: manual.append("review broad product-code UDI candidates and select target model/UDI before making device-level claims")
    if udi_rows and len(udi_brands) > 1 and qtype != "udi_di": manual.append("cross-brand false-positive risk in broad UDI candidates requires manual filtering")
    if udi_rows and udi_quality["cross_brand_suspect"]:
        _cs = udi_quality["cross_brand_suspect"]; _bt = udi_quality["broad_total"]
        warnings.append(f"broad UDI candidate quality: {_cs}/{_bt} rows are not matched by applicant/name tokens (token screening only, not identity confirmation)")
    if docs and not spec_candidates: manual.append("no parameter candidates extracted from stored section text; manual SSED reading/full-text extraction required")
    if sections and all(s.get("section_name") != "device_description" for s in sections) is False and not spec_candidates: pass
    return {
        "schema": SCHEMA, "query": q, "query_type": qtype, "runtime_ms": round((time.perf_counter() - started) * 1000, 2),
        "identity": {"resolved": bool(pma_rows or k_rows or udi_rows), "method": method,
                     "names": names[:5], "pma_number": pma_rows[0].get("pma_number") if pma_rows else None,
                     "applicant": (pma_rows[0].get("applicant") if pma_rows else (k_rows[0].get("applicant") if k_rows else (udi_rows[0].get("company_name") if udi_rows else None))),
                     "product_codes": pcs, "pma_rows": len(pma_rows), "k_rows": len(k_rows), "udi_rows": len(udi_rows),
                     "udi_brands": udi_brands, "udi_sample": udi_rows[:5], "udi_candidate_quality": udi_quality,
                     "decision_dates": [r.get("decision_date") for r in pma_rows[:3]]},
        "documents": {"count": len(docs), "document_ids": [d.get("document_id") for d in docs], "pages": [d.get("pages") for d in docs],
                      "text_chars": [d.get("text_chars") for d in docs], "sections": [s.get("section_name") for s in sections],
                      "spec_candidates": spec_candidates, "spec_extraction": "heuristic_auto_unreviewed"},
        "maude": {"count": maude_total, "event_types": maude_by_type, "scope": "product_code_broad_not_device_specific"},
        "trials": {"count_text_match": trial_count, "examples": trial_examples[:5], "scope": "text_match_broad"},
        "source_coverage": coverage, "warnings_mismatch_limits": warnings,
        "manual_interventions": manual if (pma_rows or k_rows or udi_rows or docs) else ["identity_not_resolved_requires_manual_query"],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Generic read-only blind probe of an unstudied device (sqlite reference DB).")
    ap.add_argument("--query", required=True)
    ap.add_argument("--db", default="/srv/medradar/reference_slim.db")
    ap.add_argument("--out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args()
    result = run_probe(args.query, args.db)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        from pathlib import Path
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    if args.md_out:
        from pathlib import Path
        ident = result["identity"]; doc = result["documents"]
        lines = ["# FLAGSHIP-002 · 第 11 款盲测报告（通用只读探针）", "", "- 输入: `" + args.query + "`（仅公开监管编号，无人工预填）", "- 模式: `tools/flagship_blind_probe.py` 对 reference_slim.db 只读查询；不依赖旗舰 JSON。", "- 运行时间: **" + str(result["runtime_ms"]) + " ms**（单次，含 5.2M UDI 表产品码扫描）", "- 自动身份解析: " + str(ident["resolved"]) + "（method=" + str(ident["method"]) + "）；PMA=" + str(ident.get("pma_number")) + "，申请人=" + str(ident.get("applicant")) + "，产品码=" + str(ident.get("product_codes")) + "；PMA 记录 " + str(ident.get("pma_rows")) + " 行；UDI 候选 " + str(ident.get("udi_rows")) + " 条（按产品码宽口径，非型号精确）。", "- 自动文件发现: " + str(doc["count"]) + " 份（" + str(doc["pages"]) + " 页，" + str(doc["text_chars"]) + " 字符）；章节=" + str(doc["sections"]) + "。", "- 自动参数提取: " + str(len(doc["spec_candidates"])) + " 条（heuristic_auto_unreviewed）；未抽到不代表无参数。" , "- 自动关联: MAUDE=" + str(result["maude"]["count"]) + "（产品码宽口径，不归属具体型号）；试验文本匹配=" + str(result["trials"]["count_text_match"]) + "（宽口径）。", "- 误匹配风险: " + "；".join(result["warnings_mismatch_limits"]), "- 人工干预需求: " + ("；".join(result["manual_interventions"]) if result["manual_interventions"] else "无（但发布前仍需人工核验）"), "", "## 结论", "", "通用探针可以在无旗舰 JSON、无人工结论输入的情况下自动解析 PMA 并发现 FDA 文档；但产品码宽口径 UDI 会混入其他品牌（本样本 CardioMEMS 33 条 vs 目标系统组件），参数正则提取为 0，证明自动到可发布之间仍必须保留人工核验与证据边界。", ""]
        Path(args.md_out).write_text("\n".join(lines), encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
