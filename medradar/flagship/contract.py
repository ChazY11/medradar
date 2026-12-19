"""Canonical FLAGSHIP-001 product contract builder, validator and verifier."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from .sections import audit_document_sections
from .quality import summarize_contract
from .spec_schema import classify_parameter, load_schemas

CONTRACT_VERSION = "flagship-001.contract.v1"
ENTITY_TYPES = ("Manufacturer","Company","ProductFamily","Product","ProductVariant","DeviceIdentifier",
    "RegulatorySubmission","TechnicalSpecification","Component","Material","VerificationTest","ClinicalTrial",
    "Publication","Patent","AdverseEvent","Recall","SafetyNotice","ProductImage","SourceDocument","EvidenceClaim",
    "Relationship","ResearchQuestion","ResearchReport","ResearchRun")
ALLOWED_PREDICATES = ("manufactured_by","belongs_to_family","variant_of","part_of_system","compatible_with",
    "regulated_under","predicate_of","successor_of","tested_in","studied_in","subject_of_recall","reported_in",
    "candidate_patent","confirmed_patent","has_component","has_material","has_identifier","owned_by","related_variant","competes_with")
ALLOWED_ORIGINS = ("AUTO_EXISTING","AUTO_NEW","AGENT_RESEARCH","MANUAL_VERIFIED","UNKNOWN")
ALLOWED_VERIFICATION = ("confirmed","supported","candidate","conflict","unknown")
COVERAGE_STATUSES = ("found","no_data","not_connected","inaccessible","failed")


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slug(value: Any) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", str(value or "").casefold())).strip("-")[:80]


def stable_id(kind: str, *parts: Any) -> str:
    key = "|".join(str(p or "") for p in parts)
    return f"{kind}:{hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]}"


def _source_ids(value: Any) -> list[str]:
    if isinstance(value, list): raw = " ".join(str(x) for x in value)
    else: raw = str(value or "")
    return sorted(set(re.findall(r"\b[A-Z]\d{2}\b", raw)))


def _origin(value: Any) -> str:
    text = str(value or "").casefold()
    if "existing" in text or "radar" in text: return "AUTO_EXISTING"
    if "manual" in text or "human" in text: return "MANUAL_VERIFIED"
    if "founder" in text and "verified" in text: return "MANUAL_VERIFIED"
    if "founder" in text or "automated" in text or "new" in text: return "AUTO_NEW"
    if "agent" in text or "research" in text: return "AGENT_RESEARCH"
    return "UNKNOWN"


def _verification(grade: Any, status_text: Any = "") -> str:
    g = str(grade or "").upper(); s = str(status_text or "").casefold()
    if "conflict" in s or "dispute" in s: return "conflict"
    if "candidate" in s or g == "E": return "candidate"
    if "unknown" in s or g in ("", "UNKNOWN"): return "unknown"
    if g.startswith("A") or g in ("A", "A/B"): return "confirmed"
    if g.startswith(("B", "C")): return "supported"
    return "supported"


def _ent(kind: str, eid: str, **fields: Any) -> dict[str, Any]:
    row = {"id": eid, "type": kind}; row.update(fields); return row


def _claim(claims: list[dict[str, Any]], *, subject_id: str, claim_type: str, value: Any, unit: Any = None,
           conditions: Any = "", source_id: str | None = None, source_ids: list[str] | None = None, source_url: str | None = None,
           page_or_section: Any = None, evidence_excerpt: str = "", match_method: str = "curated_evidence",
           evidence_grade: str = "C", verification_status: str = "supported", observed_at: str | None = None,
           conflict_status: str = "none", automation_origin: str = "AGENT_RESEARCH", normalized_value: Any = None,
           source_table: str | None = None) -> dict[str, Any]:
    ids = list(dict.fromkeys(([source_id] if source_id else []) + (source_ids or [])))
    claim = {"claim_id": stable_id("claim", subject_id, claim_type, str(value), str(unit or ""), str(conditions or "")),
             "subject_id": subject_id, "claim_type": claim_type, "value": value, "normalized_value": normalized_value if normalized_value is not None else value,
             "unit": unit, "conditions": conditions, "source_id": source_id or (ids[0] if ids else None), "source_ids": ids,
             "source_url": source_url, "page_or_section": page_or_section, "evidence_excerpt": str(evidence_excerpt or "")[:800],
             "match_method": match_method, "evidence_grade": evidence_grade, "verification_status": verification_status,
             "observed_at": observed_at, "conflict_status": conflict_status, "automation_origin": automation_origin,
             "source_table": source_table}
    if not any(c["claim_id"] == claim["claim_id"] for c in claims): claims.append(claim)
    return claim


def _add_rel(rels: list[dict[str, Any]], subject_id: str, predicate: str, object_id: str, *, scope: str = "device",
             source_ids: list[str] | None = None, evidence_grade: str = "A", verification_status: str = "confirmed",
             note: str = "", claim_ids: list[str] | None = None) -> None:
    rid = stable_id("rel", subject_id, predicate, object_id, scope)
    if any(r["id"] == rid for r in rels): return
    rels.append({"id": rid, "subject_id": subject_id, "predicate": predicate, "object_id": object_id,
                 "scope": scope, "source_ids": source_ids or [], "evidence_grade": evidence_grade,
                 "verification_status": verification_status, "evidence_claim_ids": claim_ids or [], "note": note})


def _norm_unit(unit: Any) -> str:
    u = str(unit or "").strip().casefold().replace(" ", "")
    return {"french": "f", "inch": "in", "degc": "°c", "degrees c": "°c"}.get(u, u)


def _value_unit_keys(value: Any, unit: Any) -> set[tuple[str, str]]:
    keys: set[tuple[str, str]] = set()
    sv = str(value or "").strip()
    if not sv: return keys
    keys.add((sv.casefold(), _norm_unit(unit)))
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(French|F|mm|cm|in|inch|°C|degC)\b", sv, re.I)
    if m:
        keys.add((m.group(1), _norm_unit(m.group(2))))
    if unit:
        m2 = re.match(r"^\s*(-?\d+(?:\.\d+)?)\b", sv)
        if m2:
            keys.add((m2.group(1), _norm_unit(unit)))
    return keys


def build_contract(seed: dict[str, Any], resolution: dict[str, Any] | None, collection: dict[str, Any], *,
                   run: dict[str, Any] | None = None, generated_at: str | None = None) -> dict[str, Any]:
    ident = seed.get("identity") or {}; product_id = str(seed.get("product_id") or "")
    sslug = slug(seed.get("slug") or product_id); generated_at = generated_at or utc_now()
    target_id = f"variant:{sslug}"; prod_id = f"product:{sslug}"; family_id = f"family:{sslug}"
    manufacturer_id = f"manufacturer:{slug(ident.get('manufacturer') or 'unknown')}"
    company_id = f"company:{slug(ident.get('company') or ident.get('manufacturer') or 'unknown')}"
    system_name = str(ident.get("system") or "").strip(); system_id = f"product:system:{slug(system_name)}" if system_name else None
    ref = str(ident.get("ref") or ""); di = str(ident.get("udi_di") or ""); pma = str(ident.get("pma") or "")
    dossier = collection.get("dossier") if isinstance(collection.get("dossier"), dict) else {}
    pdf_audit = collection.get("pdf_audit") if isinstance(collection.get("pdf_audit"), dict) else {}
    reference = collection.get("reference") or {}; radar = collection.get("radar") or {}
    section_audit = audit_document_sections(reference)
    dossier_sources = dossier.get("sources") or [] if dossier else []
    source_map = {str(s.get("id")): s for s in dossier_sources if isinstance(s, dict) and s.get("id")}
    def _src_url(sid: str | None) -> str | None:
        s = source_map.get(str(sid)) if sid else None
        return str(s.get("url")) if s and s.get("url") else None
    def _src_origin(sid: str | None) -> str:
        s = source_map.get(str(sid)) if sid else None
        return _origin(s.get("origin")) if s else "AGENT_RESEARCH"
    def _find_source(*needles: str, types: tuple[str, ...] = ()) -> str | None:
        for sid, s in source_map.items():
            hay = " ".join(str(s.get(k) or "") for k in ("title","publisher","type","url","note")).casefold()
            if (types and str(s.get("type") or "").casefold() in types) or any(n.casefold() in hay for n in needles):
                return str(sid)
        return None
    reg_src = _find_source("pma", types=("regulatory_database","pma_database","pma_registry","pma_supplement_approval_letter")) or _find_source("openfda")
    official_src = _find_source("ssed", "premarket_technical_file", "ifu", types=("premarket_technical_file","ifu"))
    ifu_src = _find_source("ifu", types=("ifu",)) or official_src
    trial_src = _find_source("clinicaltrials", "ct.gov", types=("clinical_trial","clinical_trial_registry"))
    recall_src = _find_source("recall", types=("recall",))
    recall_src = _find_source("recall", types=("recall",))
    label_src = _find_source("media", "news", types=("media",))
    patent_src = _find_source("patent", types=("patent",))
    maude_src = _find_source("maude", types=("adverse_event",))
    maude31_src = _find_source("31mm", "31 mm", types=("postmarket_maude_analysis",))
    radar_src = _find_source("radar.db", "medradar radar", types=("internal_database",))
    E: dict[str, list[dict[str, Any]]] = {k: [] for k in ENTITY_TYPES}
    claims: list[dict[str, Any]] = []; rels: list[dict[str, Any]] = []
    seed_src = "SRC-SEED"; observed_at = generated_at
    # --- sources
    E["SourceDocument"].append(_ent("SourceDocument", seed_src, title="FLAGSHIP-001 confirmed product seed", url=None, publisher="MedRadar", source_type="seed", evidence_grade="A", note="; ".join(seed.get("sources") or []), automation_origin="MANUAL_VERIFIED", accessed_at=generated_at))
    for s in dossier_sources:
        sid = str(s.get("id"))
        E["SourceDocument"].append(_ent("SourceDocument", sid, title=s.get("title"), url=s.get("url"), publisher=s.get("publisher"), source_type=s.get("type") or s.get("source_type"), evidence_grade=s.get("evidence_grade") or s.get("grade"), note=s.get("note"), automation_origin=_origin(s.get("origin")), accessed_at=generated_at))
    for doc in reference.get("fda_document") or []:
        if not isinstance(doc, dict): continue
        did = str(doc.get("document_id"))
        dsrc = "DB-FDA-" + did
        meta = {k: doc.get(k) for k in ("document_id","product_id","submission_kind","source_url","sha256","bytes","pages","text_chars","text_state","fetched_at","licence_note")}
        E["SourceDocument"].append(_ent("SourceDocument", dsrc, title=doc.get("title"), url=doc.get("source_url"), publisher="FDA",
                                        source_type=doc.get("submission_kind"), evidence_grade="A", note=f"pages={doc.get('pages')}; text_chars={doc.get('text_chars')}; text_state={doc.get('text_state')}; sha256={doc.get('sha256')}",
                                        automation_origin="AUTO_EXISTING", accessed_at=doc.get("fetched_at") or generated_at, source_ids=[]))
        _claim(claims, subject_id=target_id, claim_type="fda_document_inventory", value=meta,
               conditions=f"submission_kind={doc.get('submission_kind')}; text_state={doc.get('text_state')}; sha256-bound source file metadata only",
               source_id=dsrc, source_url=doc.get("source_url"), evidence_excerpt=str(doc.get("title") or "")[:500],
               match_method="reference_snapshot_query", evidence_grade="A", verification_status="confirmed", observed_at=observed_at,
               automation_origin="AUTO_EXISTING", source_table="reference_slim.fda_document")
    # --- manufacturer/company/family/product/system/variant
    E["Manufacturer"].append(_ent("Manufacturer", manufacturer_id, canonical_name=ident.get("manufacturer"), aliases=[], automation_origin="MANUAL_VERIFIED", source_ids=[seed_src], observed_at=observed_at))
    E["Company"].append(_ent("Company", company_id, canonical_name=ident.get("company") or ident.get("manufacturer"), parent_company_id=manufacturer_id, regulatory_applicant=True, automation_origin="MANUAL_VERIFIED", source_ids=[seed_src], observed_at=observed_at))
    E["ProductFamily"].append(_ent("ProductFamily", family_id, name=ident.get("family") or ident.get("product"), manufacturer_id=manufacturer_id, system_id=system_id, automation_origin="MANUAL_VERIFIED", source_ids=[seed_src], observed_at=observed_at))
    E["Product"].append(_ent("Product", prod_id, name=ident.get("product") or ident.get("family"), family_id=family_id, role="device_generation", system_id=system_id, automation_origin="MANUAL_VERIFIED", source_ids=[seed_src], observed_at=observed_at))
    if system_id and system_name:
        E["Product"].append(_ent("Product", system_id, name=system_name, family_id=None, role="system", automation_origin="MANUAL_VERIFIED", source_ids=[seed_src], observed_at=observed_at))
    target_variant = _ent("ProductVariant", target_id, product_id=prod_id, family_id=family_id, system_id=system_id,
                          label=ident.get("variant_label"), size_mm=ident.get("size_mm"), ref=ref, udi_di=di,
                          is_target=True, variant_scope="target", automation_origin="MANUAL_VERIFIED", source_ids=[seed_src], observed_at=observed_at)
    E["ProductVariant"].append(target_variant)
    # identifiers for target
    for ident_type, val, authority in (("ref", ref, "manufacturer"), ("udi_di", di, "GS1/FDA UDI"), ("pma", pma, "FDA"), ("product_code", ident.get("product_code"), "FDA")):
        if not val: continue
        iid = f"identifier:{ident_type}:{slug(val)}"
        E["DeviceIdentifier"].append(_ent("DeviceIdentifier", iid, identifier_type=ident_type, value=val, issuing_authority=authority, belongs_to_variant_id=target_id, is_target=True, automation_origin="MANUAL_VERIFIED", source_ids=[seed_src], observed_at=observed_at))
        _add_rel(rels, target_id, "has_identifier", iid, scope="variant", source_ids=[seed_src], evidence_grade="A", note=ident_type)
    for rnum in ident.get("recall_numbers") or []:
        iid = f"identifier:recall:{slug(rnum)}"; E["DeviceIdentifier"].append(_ent("DeviceIdentifier", iid, identifier_type="recall_number", value=rnum, issuing_authority="FDA", belongs_to_variant_id=target_id, is_target=True, automation_origin="MANUAL_VERIFIED", source_ids=[seed_src], observed_at=observed_at))
    for nct in ident.get("clinical_trials") or []:
        iid = f"identifier:nct:{slug(nct)}"; E["DeviceIdentifier"].append(_ent("DeviceIdentifier", iid, identifier_type="nct", value=nct, issuing_authority="ClinicalTrials.gov", belongs_to_variant_id=target_id, is_target=True, automation_origin="MANUAL_VERIFIED", source_ids=[seed_src], observed_at=observed_at))
    # other observed variants (from reference UDI rows + seed notes); never target
    seen_refs = {ref.upper()}
    nav_id = None; nav_family_id = None
    def add_variant(row_ref: str, row_di: str, brand: str, company: str, codes: Any, reason: str) -> None:
        nonlocal nav_id, nav_family_id
        if not row_ref or row_ref.upper() in seen_refs: return
        seen_refs.add(row_ref.upper())
        is_nav = "NAV" in str(brand or "").upper() or "NAV" in str(reason or "").upper()
        vid = f"variant:ref:{row_ref}"
        if is_nav:
            if not nav_family_id:
                nav_family_id = f"family:{sslug}:nav"; nav_id = f"product:{sslug}:nav"
                E["ProductFamily"].append(_ent("ProductFamily", nav_family_id, name=(brand or ((ident.get("brand") or ident.get("family") or "") + " NAV").strip()), manufacturer_id=manufacturer_id, system_id=system_id, automation_origin="AUTO_EXISTING", source_ids=[seed_src], observed_at=observed_at))
                E["Product"].append(_ent("Product", nav_id, name=brand or ((ident.get("brand") or ident.get("family") or "") + " NAV").strip(), family_id=nav_family_id, role="device_generation", system_id=system_id, automation_origin="AUTO_EXISTING", source_ids=[seed_src], observed_at=observed_at))
            fam, prod = nav_family_id, nav_id
        else:
            fam, prod = family_id, prod_id
        E["ProductVariant"].append(_ent("ProductVariant", vid, product_id=prod, family_id=fam, system_id=system_id, label=None, size_mm=None, ref=row_ref, udi_di=row_di, brand_name=brand, company_name=company, product_codes=codes if isinstance(codes, list) else [], is_target=False, variant_scope="nav_variant" if is_nav else "other_variant", evidence_note=reason, automation_origin="AUTO_EXISTING" if row_ref in {str(r.get("version_or_model") or "") for r in reference.get("udi_device") or []} else "MANUAL_VERIFIED", source_ids=[seed_src], observed_at=observed_at))
        _add_rel(rels, vid, "variant_of", prod, scope="variant", source_ids=[seed_src], evidence_grade="B" if is_nav else "C", verification_status="supported", note=reason)
        _add_rel(rels, vid, "belongs_to_family", fam, scope="variant", source_ids=[seed_src], evidence_grade="C", verification_status="supported", note=reason)
        if row_di: E["DeviceIdentifier"].append(_ent("DeviceIdentifier", f"identifier:udi_di:{slug(row_di)}", identifier_type="udi_di", value=row_di, issuing_authority="GS1/FDA UDI", belongs_to_variant_id=vid, is_target=False, automation_origin="AUTO_EXISTING", source_ids=[seed_src], observed_at=observed_at))
        if row_ref: E["DeviceIdentifier"].append(_ent("DeviceIdentifier", f"identifier:ref:{slug(row_ref)}", identifier_type="ref", value=row_ref, issuing_authority="manufacturer", belongs_to_variant_id=vid, is_target=False, automation_origin="AUTO_EXISTING", source_ids=[seed_src], observed_at=observed_at))
    for r in reference.get("udi_device") or []:
        add_variant(str(r.get("version_or_model") or r.get("catalog_number") or ""), str(r.get("di") or str(r.get("device_key") or "").replace("di:", "")), str(r.get("brand_name") or ""), str(r.get("company_name") or ""), r.get("product_codes"), "reference_slim.udi_device observed row")
    for v in seed.get("other_observed_variants") or []:
        if isinstance(v, dict): add_variant(str(v.get("ref") or ""), str(v.get("udi_di") or ""), "", "", [], str(v.get("reason") or "other observed variant"))
    if system_id:
        _add_rel(rels, target_id, "part_of_system", system_id, scope="variant", source_ids=[seed_src], evidence_grade="B", verification_status="supported", note=f"{ident.get('brand')} variant is used with {system_name}")
    _add_rel(rels, target_id, "variant_of", prod_id, scope="variant", source_ids=[seed_src], evidence_grade="A")
    _add_rel(rels, target_id, "belongs_to_family", family_id, scope="variant", source_ids=[seed_src], evidence_grade="A")
    _add_rel(rels, target_id, "manufactured_by", manufacturer_id, scope="device", source_ids=[seed_src], evidence_grade="A")
    _add_rel(rels, company_id, "owned_by", manufacturer_id, scope="company", source_ids=[seed_src], evidence_grade="C", verification_status="supported", note="regulatory applicant is Farapulse, Inc.; parent Boston Scientific")
    # --- regulatory submissions from real DB snapshot/live
    pma_rows = reference.get("pma_approval") or []
    pma_entities = []
    for idx, r in enumerate(pma_rows):
        sn = str(r.get("supplement_number") or "")
        sid = f"submission:{pma}:{sn or 'ORIGINAL'}"
        E["RegulatorySubmission"].append(_ent("RegulatorySubmission", sid, submission_number=pma, supplement_number=sn or None, applicant=r.get("applicant"), trade_name=r.get("trade_name"), generic_name=r.get("generic_name"), product_code=r.get("product_code"), decision_date=r.get("decision_date") or r.get("decision"), decision_code=r.get("decision_code"), supplement_type=r.get("supplement_type"), supplement_reason=r.get("supplement_reason"), advisory_committee=r.get("advisory_committee"), device_class=r.get("device_class"), regulation_number=r.get("regulation_number"), source_url=r.get("source_url"), scope="system", automation_origin="AUTO_EXISTING", source_ids=([reg_src] if reg_src else []), observed_at=observed_at, source_table="reference_slim.pma_approval"))
        pma_entities.append((sid, sn))
    orig_sid = next((sid for sid, sn in pma_entities if not sn), pma_entities[0][0] if pma_entities else None)
    if not pma_entities and pma:
        orig_sid = f"submission:{pma}:ORIGINAL"
        E["RegulatorySubmission"].append(_ent("RegulatorySubmission", orig_sid, submission_number=pma, supplement_number=None, scope="system", automation_origin="AUTO_EXISTING", source_ids=([reg_src] if reg_src else []), observed_at=observed_at))
    if orig_sid:
        _add_rel(rels, target_id, "regulated_under", orig_sid, scope="system", source_ids=([x for x in (reg_src, official_src) if x]), evidence_grade="A", verification_status="supported", note=f"PMA {pma} is system-level; does not uniquely identify {ident.get('variant_label') or 'variant'}")
        if system_id: _add_rel(rels, system_id, "regulated_under", orig_sid, scope="system", source_ids=([x for x in (reg_src, official_src) if x]), evidence_grade="A")
        _claim(claims, subject_id=target_id, claim_type="pma_record_count", value=len(pma_entities) or None, unit="records", conditions=f"pma={pma}; system-level PMA records", source_id=reg_src, source_url=_src_url(reg_src), evidence_excerpt=f"openFDA pma_approval rows for {pma}: {len(pma_entities)}", match_method="reference_snapshot_query" if reference.get("pma_approval") else "dossier", evidence_grade="A", verification_status="confirmed" if pma_entities else "supported", observed_at=observed_at, automation_origin="AUTO_EXISTING" if pma_entities else "AGENT_RESEARCH", source_table="reference_slim.pma_approval")
    # --- dossier: indications & regulatory claims
    ind = dossier.get("indications") or {}
    if ind.get("original_approval"):
        _claim(claims, subject_id=target_id, claim_type="indication_original_approval", value=ind.get("original_approval"), conditions="original PMA/SSED context; not a variant-specific outcome", source_id=official_src, source_url=_src_url(official_src), evidence_excerpt=str(ind.get("original_approval"))[:400], match_method="dossier_regulatory_extraction", evidence_grade="A", verification_status="confirmed", observed_at=observed_at, automation_origin=_src_origin(official_src))
    if ind.get("subsequent_labeling"):
        ind_sids = _source_ids(ind.get("source_ids"))
        sub_src = next((x for x in ind_sids if str((source_map.get(x) or {}).get("type") or "") in ("pma_supplement_approval_letter","pma_supplement_ssed","ifu")), label_src)
        ind_status = str(ind.get("status") or "")
        resolved = "resolved" in ind_status.casefold()
        sub_grade = str((source_map.get(sub_src) or {}).get("evidence_grade") or ("A" if resolved else "D"))
        _claim(claims, subject_id=target_id, claim_type="indication_subsequent_labeling", value=ind.get("subsequent_labeling"), conditions=ind_status or ("resolved by primary supplement documents" if resolved else "conflict retained"), source_id=sub_src, source_ids=ind_sids, source_url=_src_url(sub_src), evidence_excerpt=str(ind.get("subsequent_labeling"))[:500], match_method="dossier_regulatory_extraction", evidence_grade=sub_grade, verification_status=("confirmed" if resolved and sub_grade.startswith("A") else _verification(sub_grade, ind_status)), observed_at=observed_at, conflict_status=("resolved" if resolved else "unresolved"), automation_origin=_src_origin(sub_src))
    tech = dossier.get("technology_principle") or {}
    if tech.get("generic_principle"):
        _claim(claims, subject_id=target_id, claim_type="technology_principle_generic", value=tech.get("generic_principle"), conditions="generic mechanism; not product-specific waveform/algorithm", source_id=official_src, source_ids=[x for x in (official_src, ifu_src) if x], source_url=_src_url(official_src), evidence_excerpt=str(tech.get("generic_principle"))[:800], match_method="dossier_technology_extraction", evidence_grade="B", verification_status="supported", observed_at=observed_at, automation_origin="AGENT_RESEARCH")
    for nd in tech.get("not_disclosed") or []:
        _claim(claims, subject_id=target_id, claim_type="technology_not_disclosed", value=str(nd), conditions="not publicly disclosed; do not infer engineering values", source_id=None, source_url=None, evidence_excerpt=str(nd)[:500], match_method="dossier_gap_extraction", evidence_grade="E", verification_status="unknown", observed_at=observed_at, automation_origin="AGENT_RESEARCH")
    for gen in dossier.get("generation_evolution") or []:
        if not isinstance(gen, dict): continue
        gsids = _source_ids(gen.get("evidence")); gsrc = gsids[0] if gsids else None
        _claim(claims, subject_id=target_id, claim_type="generation_evolution", value=f"{gen.get('label')}: {gen.get('relation')}", conditions=f"relation_scope={gen.get('relation')}; status={gen.get('status') or 'declared'}", source_id=gsrc, source_ids=gsids, source_url=_src_url(gsrc), evidence_excerpt=str(gen.get("relation") or "")[:500], match_method="dossier_evolution_extraction", evidence_grade=str(gen.get("grade") or "C").split("/")[0], verification_status=_verification(gen.get("grade"), gen.get("status")), observed_at=observed_at, automation_origin=_src_origin(gsrc))
        # --- early/minimal dossier fields (v0.1 products such as MICRA-AV2)
    if isinstance(dossier.get("udi"), dict) and dossier.get("udi"):
        udi_src = next((sid for sid, s in source_map.items() if "udi" in " ".join(str(s.get(k) or "") for k in ("title","url","note")).casefold()), official_src)
        _claim(claims, subject_id=target_id, claim_type="udi_record_attributes", value=dossier.get("udi"),
               conditions="openFDA UDI record attributes; is_combination_product field requires IFU/regulatory context",
               source_id=udi_src, source_url=_src_url(udi_src), evidence_excerpt=json.dumps(dossier.get("udi"), ensure_ascii=False)[:700],
               match_method="dossier_udi_extraction", evidence_grade="A", verification_status="confirmed", observed_at=observed_at, automation_origin=_src_origin(udi_src))
    if isinstance(dossier.get("regulatory"), dict) and dossier.get("regulatory"):
        reg = dossier.get("regulatory") or {}
        rsrc = next((sid for sid, s in source_map.items() if "pma" in " ".join(str(s.get(k) or "") for k in ("title","url","note")).casefold()), reg_src)
        _claim(claims, subject_id=target_id, claim_type="regulatory_anchor_record", value=reg,
               conditions=f"pma={reg.get('pma')}; supplement={reg.get('supplement')}; decision={reg.get('decision_date')}; family/device-level regulatory record",
               source_id=rsrc, source_url=_src_url(rsrc), evidence_excerpt=json.dumps(reg, ensure_ascii=False)[:700],
               match_method="dossier_regulatory_extraction", evidence_grade="A", verification_status="confirmed", observed_at=observed_at, automation_origin=_src_origin(rsrc))
    for tr in dossier.get("clinical_trial_candidates") or []:
        if not isinstance(tr, dict): continue
        nct = str(tr.get("nct") or ""); tid = f"trial:{nct}" if nct else stable_id("trial", sslug, tr.get("title"))
        if not any(t.get("id") == tid for t in E["ClinicalTrial"]):
            E["ClinicalTrial"].append(_ent("ClinicalTrial", tid, nct=nct or None, title=tr.get("title"), status=tr.get("status"),
                                           enrollment=tr.get("enrollment"), sponsor=tr.get("sponsor"), scope="registry_candidate",
                                           note=tr.get("note"), automation_origin="AGENT_RESEARCH", source_ids=[], observed_at=observed_at))
            _add_rel(rels, target_id, "studied_in", tid, scope="registry_candidate", source_ids=["M03"] if "M03" in source_map else [],
                     evidence_grade="B", verification_status="candidate", note=f"registry candidate only; {tr.get('note') or 'not an approval trial'}")
            _claim(claims, subject_id=tid, claim_type="clinical_trial_candidate", value=f"{nct}: {tr.get('title')}",
                   conditions=f"status={tr.get('status')}; note={tr.get('note')}; candidate registry entry, not product approval evidence",
                   source_id=next((sid for sid in source_map if "clinicaltrials" in (str(source_map[sid].get("title")) + str(source_map[sid].get("url"))).casefold()), None),
                   evidence_excerpt=str(tr.get("note") or tr.get("title") or "")[:500], match_method="dossier_trial_candidate_extraction",
                   evidence_grade="B", verification_status="candidate", observed_at=observed_at, automation_origin="AGENT_RESEARCH")
    if isinstance(dossier.get("clinical_evidence_status"), dict) and dossier.get("clinical_evidence_status"):
        ces = dossier.get("clinical_evidence_status") or {}
        ces_src = next((sid for sid, sm in source_map.items() if any(k in " ".join(str(sm.get(k) or "") for k in ("title","url","note")).casefold() for k in ("clinicaltrials","hta","medtronic","status"))), trial_src)
        _claim(claims, subject_id=target_id, claim_type="clinical_evidence_status", value=ces,
               conditions=f"as_of={ces.get('as_of')}; AV2-specific published clinical studies not established per dossier review; ongoing registry studies are not approval evidence; keep legacy Micra vs AV2 boundary",
               source_id=ces_src, source_url=_src_url(ces_src), evidence_excerpt=json.dumps(ces, ensure_ascii=False)[:700], match_method="dossier_clinical_evidence_status",
               evidence_grade="C", verification_status="supported", observed_at=observed_at, automation_origin="AGENT_RESEARCH")
    for q in dossier.get("open_items") or []:
        qid = stable_id("question", sslug, q)
        if not any(x.get("id") == qid for x in E["ResearchQuestion"]):
            E["ResearchQuestion"].append(_ent("ResearchQuestion", qid, question=str(q), status="open", priority="unspecified", basis="dossier open_items", source_ids=[], observed_at=observed_at))
    # --- specifications -> TechnicalSpecification + claims
    for idx, sp in enumerate(dossier.get("specifications") or []):
        if not isinstance(sp, dict): continue
        param = str(sp.get("parameter") or ""); val = sp.get("value"); unit = sp.get("unit") or None
        if not param: continue
        spid = stable_id("spec", sslug, param, str(val), str(unit), str(sp.get("applies_to") or ""))
        sids = _source_ids(sp.get("source")); primary = sids[0] if sids else None
        grade = str(sp.get("grade") or "C"); status = str(sp.get("status") or "")
        E["TechnicalSpecification"].append(_ent("TechnicalSpecification", spid, parameter=param, parameter_group=classify_parameter(param, seed.get("device_type"), load_schemas()), value=val, unit=unit, applies_to=sp.get("applies_to"), condition=sp.get("condition"), evidence_grade=grade, status=status, automation_origin=_src_origin(primary), source_ids=sids, observed_at=observed_at))
        _claim(claims, subject_id=spid, claim_type="technical_specification", value=val, unit=unit, conditions=f"applies_to={sp.get('applies_to')}; condition={sp.get('condition')}", source_id=primary, source_ids=sids, source_url=_src_url(primary), page_or_section=None, evidence_excerpt=f"{param}: {val} {unit or ''} ({sp.get('applies_to') or ''} / {sp.get('condition') or ''})"[:800], match_method="dossier_specification_extraction", evidence_grade=grade, verification_status=_verification(grade, status), observed_at=observed_at, conflict_status="none", automation_origin=_src_origin(primary), source_table=str(sp.get("source") or ""))
        _add_rel(rels, target_id, "has_component", spid, scope="specification", source_ids=sids, evidence_grade=grade, verification_status=_verification(grade, status), note="specification record")
    # --- components, materials
    for idx, comp in enumerate(dossier.get("system_components") or []):
        if not isinstance(comp, dict): continue
        name = str(comp.get("component") or ""); role = str(comp.get("role") or ""); sids = _source_ids(comp.get("source")); cid = stable_id("component", sslug, name)
        if any(t.upper() in name.upper() for t in (seed.get("negative_terms") or []) if "NAV" in t.upper()):
            # sibling variant component: relate as related_variant, never compatible_with target
            rel_pred = "related_variant"
        else: rel_pred = "compatible_with"
        E["Component"].append(_ent("Component", cid, name=name, role=role, evidence_grade=comp.get("grade"), automation_origin=_src_origin(sids[0] if sids else None), source_ids=sids, observed_at=observed_at))
        _add_rel(rels, target_id, rel_pred, cid, scope="system" if rel_pred == "compatible_with" else "variant", source_ids=sids, evidence_grade=str(comp.get("grade") or "C"), verification_status=_verification(comp.get("grade")), note=role)
    materials = dossier.get("components_materials") or {}
    for item in materials.get("disclosed") or []:
        m = re.search(r"cobalt.*CAS\s*([0-9-]+)", str(item), re.I)
        if m:
            mid = "material:cobalt"; cas = m.group(1)
            E["Material"].append(_ent("Material", mid, name="cobalt", cas_number=cas, disclosed_as=str(item), evidence_grade="A", automation_origin=_src_origin(ifu_src), source_ids=([ifu_src] if ifu_src else []), observed_at=observed_at))
            _add_rel(rels, target_id, "has_material", mid, scope="variant", source_ids=([ifu_src] if ifu_src else []), evidence_grade="A", note="disclosed in source; full BOM/alloy/thickness unknown")
    # --- verification tests
    for idx, vt in enumerate(dossier.get("premarket_verification") or []):
        if not isinstance(vt, dict): continue
        vid = stable_id("test", sslug, vt.get("category"), str(idx))
        E["VerificationTest"].append(_ent("VerificationTest", vid, category=vt.get("category"), evidence=vt.get("evidence"), evidence_grade=vt.get("grade"), status=vt.get("status"), automation_origin="AGENT_RESEARCH", source_ids=[], observed_at=observed_at))
        _claim(claims, subject_id=target_id, claim_type="premarket_verification", value=vt.get("evidence"), conditions=str(vt.get("category") or ""), source_id=official_src, source_url=_src_url(official_src), evidence_excerpt=str(vt.get("evidence") or "")[:800], match_method="dossier_premarket_extraction", evidence_grade=str(vt.get("grade") or "B").split("/")[0], verification_status=_verification(vt.get("grade"), vt.get("status")), observed_at=observed_at, automation_origin="AGENT_RESEARCH")
    # --- clinical trials (dossier + DB NCT)
    trial_rows = {str(r.get("nct_id")): r for r in (reference.get("trial") or []) if r.get("nct_id")}
    trial_entities = []
    for tr in dossier.get("clinical_trials") or []:
        if not isinstance(tr, dict): continue
        nct = str(tr.get("nct") or ""); dbrow = trial_rows.get(nct, {})
        tid = f"trial:{nct}" if nct else stable_id("trial", sslug, tr.get("title"))
        E["ClinicalTrial"].append(_ent("ClinicalTrial", tid, nct=nct or None, acronym=tr.get("acronym"), title=tr.get("title") or dbrow.get("title"), status=tr.get("status") or dbrow.get("status"), enrollment=tr.get("enrollment") or dbrow.get("enrollment"), start=tr.get("start") or dbrow.get("start_date"), completion=tr.get("primary_completion") or dbrow.get("completion_date"), design=tr.get("design"), arms=tr.get("arms"), limitations=tr.get("limitations"), scope="system", automation_origin="AGENT_RESEARCH" if not dbrow else "AUTO_EXISTING", source_ids=([x for x in ([trial_src, official_src] if nct in (ident.get("clinical_trials") or []) else []) if x]), observed_at=observed_at))
        trial_entities.append((tid, nct, tr))
        trial_sids = [x for x in (trial_src, official_src) if x]
        if system_id: _add_rel(rels, system_id, "studied_in", tid, scope="system", source_ids=trial_sids, evidence_grade="A", verification_status="supported", note=f"{tr.get('acronym') or nct} is a system-level study; not variant-specific")
        _add_rel(rels, target_id, "studied_in", tid, scope="system", source_ids=trial_sids, evidence_grade="B", verification_status="supported", note="system-level clinical evidence; do not attribute to this variant alone")
        ps = tr.get("primary_safety"); pe = tr.get("primary_effectiveness")
        if ps:
            _claim(claims, subject_id=tid, claim_type="clinical_primary_safety", value=json.dumps(ps, ensure_ascii=False) if not isinstance(ps, str) else ps, conditions=f"system-level {tr.get('acronym') or nct}; do not attribute to one variant", source_id=trial_src, source_ids=trial_sids, source_url=_src_url(trial_src), evidence_excerpt=str(ps)[:700], match_method="dossier_trial_extraction", evidence_grade="A", verification_status="supported", observed_at=observed_at, automation_origin=_src_origin(trial_src))
        if pe:
            _claim(claims, subject_id=tid, claim_type="clinical_primary_effectiveness", value=json.dumps(pe, ensure_ascii=False) if not isinstance(pe, str) else pe, conditions=f"system-level {tr.get('acronym') or nct}; estimates and raw counts kept distinct", source_id=trial_src, source_ids=trial_sids, source_url=_src_url(trial_src), evidence_excerpt=str(pe)[:700], match_method="dossier_trial_extraction", evidence_grade="A", verification_status="supported", observed_at=observed_at, automation_origin=_src_origin(trial_src))
    for nct, dbrow in trial_rows.items():
        if any(nct == t[1] for t in trial_entities): continue
        tid = f"trial:{nct}"
        if any(e.get("id") == tid for e in E["ClinicalTrial"]): continue
        E["ClinicalTrial"].append(_ent("ClinicalTrial", tid, nct=nct, title=dbrow.get("title"), status=dbrow.get("status"), enrollment=dbrow.get("enrollment"), start=dbrow.get("start_date"), scope="study", automation_origin="AUTO_EXISTING", source_ids=[], observed_at=observed_at))
    # --- publications, patents, recalls, safety notices, product images, adverse events (empty unless evidenced)
    lit_source = next((sid for sid, s in source_map.items() if any(k in " ".join(str(s.get(k) or "") for k in ("title","publisher","type","url")).casefold() for k in ("europepmc","pubmed","journal"))), None)
    existing_pmids = {str(p.get("pmid")) for p in E["Publication"] if p.get("pmid")}
    for row in reference.get("paper_device_link") or []:
        if not isinstance(row, dict): continue
        pmid = str(row.get("pmid") or ""); paper_id = str(row.get("paper_id") or pmid or "")
        if pmid and pmid in existing_pmids: continue
        pid = f"publication:paper:{paper_id}" if paper_id else stable_id("publication", row.get("title"))
        level = str(row.get("match_level") or "brand")
        grade = "B" if level == "title" else "C"
        url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else None
        E["Publication"].append(_ent("Publication", pid, pmid=pmid or None, paper_id=paper_id or None, title=row.get("title"), year=row.get("year"),
                                     company=row.get("company"), brand=row.get("brand"), match_level=level, source=row.get("source"),
                                     url=url, evidence_grade=grade, automation_origin="AUTO_EXISTING", source_ids=([lit_source] if lit_source else []), observed_at=observed_at))
        _add_rel(rels, target_id, "reported_in", pid, scope="literature", source_ids=([lit_source] if lit_source else []), evidence_grade=grade,
                 verification_status="supported" if level == "title" else "candidate", note=f"paper index match_level={level}; verify model-specific relevance before clinical claims")
        _claim(claims, subject_id=target_id, claim_type="literature_index_record", value=row.get("title"), conditions=f"brand={row.get('brand')}; company={row.get('company')}; match_level={level}; year={row.get('year')}; source_index={row.get('source')}; index match not proof of model-specific clinical effect",
               source_id=lit_source, source_url=url or _src_url(lit_source), evidence_excerpt=str(row.get("title") or "")[:600], match_method="reference_paper_device_link_query",
               evidence_grade=grade, verification_status="supported" if level == "title" else "candidate", observed_at=observed_at, automation_origin="AUTO_EXISTING", source_table="reference_slim.paper_device_link")
    for lit in dossier.get("literature") or []:
        if not isinstance(lit, dict): continue
        pid = f"publication:pmid:{lit.get('pmid') or stable_id('pub', lit.get('title'))}"
        E["Publication"].append(_ent("Publication", pid, pmid=lit.get("pmid"), title=lit.get("title"), journal=lit.get("journal"), authors=lit.get("authors"), relation=lit.get("relation"), evidence_grade=lit.get("grade"), automation_origin=_src_origin(_source_ids(lit.get("source"))[0] if _source_ids(lit.get("source")) else None), source_ids=_source_ids(lit.get("source")), observed_at=observed_at))
        _add_rel(rels, target_id, "reported_in", pid, scope="literature", source_ids=_source_ids(lit.get("source")), evidence_grade=str(lit.get("grade") or "B"), verification_status="supported", note=str(lit.get("relation") or ""))
    for pat in dossier.get("patent_candidates") or []:
        if not isinstance(pat, dict): continue
        pid = f"patent:{pat.get('publication_number') or stable_id('patent', pat.get('title'))}"
        E["Patent"].append(_ent("Patent", pid, publication_number=pat.get("publication_number"), title=pat.get("title"), assignee=pat.get("assignee"), filing_date=pat.get("filing_date"), publication_date=pat.get("publication_date"), url=pat.get("url"), relation_to_product=pat.get("relation_to_product"), inventors=pat.get("inventors"), full_text_status=pat.get("full_text_status"), evidence_grade=pat.get("evidence_grade"), status=pat.get("status"), adoption_status="candidate_only", automation_origin="AGENT_RESEARCH", source_ids=([patent_src] if patent_src else []), observed_at=observed_at))
        _add_rel(rels, target_id, "candidate_patent", pid, scope="candidate", source_ids=([patent_src] if patent_src else []), evidence_grade=str(pat.get("evidence_grade") or "E"), verification_status="candidate", note="candidate only; not confirmed incorporated")
    for rec in dossier.get("recalls") or []:
        if not isinstance(rec, dict): continue
        rn = str(rec.get("number") or stable_id("recall", rec.get("product"))); rid = f"recall:{rn}"
        E["Recall"].append(_ent("Recall", rid, number=rn, cfres_id=rec.get("cfres_id"), res_event_number=rec.get("res_event_number"), firm=rec.get("firm"), product=rec.get("product"), udi_di=rec.get("udi_di"), status=rec.get("status"), event_date_initiated=rec.get("event_date_initiated"), event_date_posted=rec.get("event_date_posted"), reason=rec.get("reason"), root_cause=rec.get("root_cause"), action=rec.get("action"), batch_numbers=rec.get("batch_numbers"), limits=rec.get("limits"), automation_origin=_src_origin(_source_ids(rec.get("sources"))[0] if _source_ids(rec.get("sources")) else None), source_ids=_source_ids(rec.get("sources")), observed_at=observed_at))
        _add_rel(rels, target_id, "subject_of_recall", rid, scope="variant", source_ids=_source_ids(rec.get("sources")), evidence_grade="A", verification_status="confirmed", note="recall names REF/UDI target")
        _claim(claims, subject_id=rid, claim_type="recall_reason", value=rec.get("reason"), conditions=f"dates={rec.get('event_date_initiated')}..{rec.get('event_date_posted')}; batches={len(rec.get('batch_numbers') or [])}", source_id=(_source_ids(rec.get("sources"))[0] if _source_ids(rec.get("sources")) else recall_src), source_url=_src_url((_source_ids(rec.get("sources"))[0] if _source_ids(rec.get("sources")) else recall_src)), evidence_excerpt=str(rec.get("reason") or "")[:700], match_method="dossier_recall_extraction", evidence_grade="A", verification_status="confirmed", observed_at=observed_at, automation_origin=_src_origin("S07"))
    for ev in radar.get("radar_events") or []:
        if str(ev.get("event_type") or "") not in ("safety_event","recall"): continue
        sid = f"notice:{ev.get('event_id')}"
        E["SafetyNotice"].append(_ent("SafetyNotice", sid, event_id=ev.get("event_id"), title=ev.get("title"), source_id=ev.get("source_id"), event_date=ev.get("event_date"), first_detected_at=ev.get("first_detected_at"), event_type=ev.get("event_type"), automation_origin="AUTO_EXISTING", source_ids=["S12"], observed_at=ev.get("first_detected_at") or observed_at))
        _claim(claims, subject_id=sid, claim_type="safety_notice", value=ev.get("title"), conditions=f"source={ev.get('source_id')}; first_detected_at={ev.get('first_detected_at')}", source_id=radar_src, source_url=None, evidence_excerpt=str(ev.get("title") or "")[:500], match_method="radar_intel_event_query", evidence_grade="B", verification_status="supported", observed_at=ev.get("first_detected_at") or observed_at, automation_origin="AUTO_EXISTING")
    # MAUDE: aggregate query from dossier + local index observation
    pm = dossier.get("postmarket_maude") or {}
    if pm.get("total_at_query") is not None:
        _claim(claims, subject_id=target_id, claim_type="postmarket_maude_brand_count", value=pm.get("total_at_query"), unit="reports", conditions=f"search={pm.get('search')}; broad {ident.get('brand')} brand scope, not variant/UDI-specific; not a failure rate", source_id=maude_src, source_url=_src_url(maude_src), evidence_excerpt=str(pm.get("caveat") or "")[:600], match_method="dossier_external_query", evidence_grade="C", verification_status="supported", observed_at=observed_at, automation_origin="AUTO_NEW")
    ma31 = pm.get("maude_31mm_analysis") or {}
    if ma31.get("total") is not None:
        _claim(claims, subject_id=target_id, claim_type="postmarket_maude_31mm_analysis_count", value=ma31.get("total"), unit="reports", conditions=f"query_brand={ma31.get('query_brand')}; report-level exact brand-string filter; still not a failure rate/denominator; retrieved={ma31.get('retrieved')}", source_id=maude31_src or maude_src, source_url=_src_url(maude31_src or maude_src) or ma31.get("query_url"), evidence_excerpt=str(ma31.get("caveats") or "openFDA MAUDE exact 31MM brand analysis")[:600], match_method="dossier_external_query", evidence_grade="B", verification_status="supported", observed_at=observed_at, automation_origin=_src_origin(maude31_src or maude_src))
        for k, v in (ma31.get("event_type") or {}).items():
            _claim(claims, subject_id=target_id, claim_type="postmarket_maude_31mm_event_type_count", value=v, unit="reports", conditions=f"event_type={k}; exact brand string 31MM; report-level count, not incidence", source_id=maude31_src or maude_src, source_url=_src_url(maude31_src or maude_src), evidence_excerpt=f"MAUDE exact 31MM event_type {k}={v}", match_method="maude_31mm_report_count", evidence_grade="B", verification_status="supported", observed_at=observed_at, automation_origin="AUTO_NEW")
    mi = reference.get("maude_failure_index") or {}
    mi_norm = {"brand_matches": int(mi.get("brand_matches", mi.get("brand_farawave_count")) or 0), "model_matches": int(mi.get("model_matches", mi.get("model_target_count")) or 0), "product_code_matches": int(mi.get("product_code_matches", mi.get("qzi_count")) or 0)}
    if (reference.get("maude_failure_index") or {}).get("brand_event_types"):
        _mi2 = reference.get("maude_failure_index") or {}
        _claim(claims, subject_id=target_id, claim_type="maude_index_event_type_distribution", value={"event_types": _mi2.get("brand_event_types"), "by_year": _mi2.get("brand_by_year")}, conditions=f"brand_norm rows={_mi2.get('brand_matches')}; broad brand-level index only; not variant-specific; not a failure rate or causality", source_id=radar_src, source_url=None, evidence_excerpt=f"local maude_failure_index MICRA brand distribution; rows={_mi2.get('brand_matches')}", match_method="reference_snapshot_query", evidence_grade="C", verification_status="supported", observed_at=observed_at, automation_origin="AUTO_EXISTING", source_table="reference_slim.maude_failure_index")
    if mi_norm["brand_matches"] > 0:
        _claim(claims, subject_id=target_id, claim_type="maude_index_brand_count", value=mi_norm["brand_matches"], unit="rows", conditions=f"brand_norm={ident.get('brand')}; broad brand-level index count may include other variants/generations; not variant-specific and not a failure rate", source_id=radar_src, source_url=None, evidence_excerpt=f"local maude_failure_index brand rows={mi_norm['brand_matches']}", match_method="reference_snapshot_query", evidence_grade="C", verification_status="supported", observed_at=observed_at, automation_origin="AUTO_EXISTING", source_table="reference_slim.maude_failure_index")
    mi = reference.get("maude_failure_index") or {}
    _claim(claims, subject_id=target_id, claim_type="maude_local_index_coverage", value=mi, unit=None, conditions="reference_slim.maude_failure_index lookup for brand/model/product_code; zero is not absence", source_id=radar_src, source_url=None, evidence_excerpt=f"brand={mi.get('brand_farawave_count')}; model={mi.get('model_target_count')}; qzi={mi.get('qzi_count')}", match_method="reference_snapshot_query", evidence_grade="B", verification_status="supported" if any((v or 0) for v in mi.values()) else "unknown", observed_at=observed_at, automation_origin="AUTO_EXISTING", source_table="reference_slim.maude_failure_index")
    for cand in section_audit.get("extracted_spec_candidates") or []:
        _claim(claims, subject_id=target_id, claim_type="document_section_spec_candidate", value=cand.get("value"), unit=cand.get("unit"),
               conditions=f"locator={cand.get('locator')}; confidence={cand.get('confidence')}; review_status={cand.get('review_status')}",
               source_id=official_src, source_url=_src_url(official_src), page_or_section=cand.get("locator"),
               evidence_excerpt=str(cand.get("context") or "")[:500], match_method="fda_document_section_regex",
               evidence_grade="C", verification_status="candidate", observed_at=observed_at, automation_origin="AUTO_NEW", source_table="fda_document_section")
    for comp in dossier.get("competitors") or []:
        if not isinstance(comp, dict): continue
        cname = str(comp.get("competitor") or comp.get("name") or "").strip()
        if not cname: continue
        cpid = stable_id("product", sslug, "competitor", cname)
        csids = _source_ids(comp.get("source") or comp.get("sources") or comp.get("evidence_source"))
        _g = re.match(r"[A-E]", str(comp.get("evidence_grade") or comp.get("grade") or "C").strip().upper())
        cgrade = _g.group(0) if _g else "C"
        E["Product"].append(_ent("Product", cpid, name=cname, role="competitor", family_id=None, system_id=None,
                                 status=comp.get("status"), relation_to_target=comp.get("relation"), evidence_grade=cgrade,
                                 attributes={k: v for k, v in comp.items() if k not in ("competitor", "name")},
                                 automation_origin="AGENT_RESEARCH", source_ids=csids, observed_at=observed_at))
        _add_rel(rels, target_id, "competes_with", cpid, scope="market", source_ids=csids, evidence_grade=cgrade,
                 verification_status=_verification(cgrade, comp.get("status")), note=f"competitor landscape: {comp.get('status') or 'status not stated'}")
        _claim(claims, subject_id=target_id, claim_type="competitor_landscape", value=cname,
               conditions=f"competitor_status={comp.get('status')}; evidence_grade={cgrade}; not a head-to-head clinical claim unless explicitly stated",
               source_id=(csids[0] if csids else None), source_ids=csids, source_url=_src_url(csids[0] if csids else None),
               evidence_excerpt=json.dumps(comp, ensure_ascii=False)[:700], match_method="dossier_competitor_extraction",
               evidence_grade=cgrade, verification_status=_verification(cgrade, comp.get("status")), observed_at=observed_at, automation_origin="AGENT_RESEARCH")
    pdf_summary: list[dict[str, Any]] = []
    pdf_candidates_by_value: dict[tuple[str, str], list[str]] = {}
    for d in pdf_audit.get("documents") or []:
        if not isinstance(d, dict): continue
        doc = d.get("document") or {}; audit = d.get("audit") or {}
        doc_id = str(doc.get("doc_id") or ""); kind = str(doc.get("kind") or "")
        psrc = "PDF-" + (doc_id or stable_id("pdf", doc.get("sha256"))[:8])
        p_url = doc.get("source_url") or f"https://www.accessdata.fda.gov/cdrh_docs/pdf23/{doc_id}.pdf" if doc_id else None
        E["SourceDocument"].append(_ent("SourceDocument", psrc, title=f"{doc_id} {kind} (page-level audit)", url=p_url, publisher="FDA",
                                        source_type=kind, evidence_grade="A", note=f"sha256={doc.get('sha256')}; pages={doc.get('pages')}; integrity={audit.get('document_integrity')}; no full text committed",
                                        automation_origin="AUTO_NEW", accessed_at=pdf_audit.get("generated_at") or generated_at, source_ids=[]))
        pdf_summary.append({"doc_id": doc_id, "kind": kind, "sha256": doc.get("sha256"), "pages": doc.get("pages"),
                            "integrity": audit.get("document_integrity"), "empty_pages": len(audit.get("empty_pages") or []),
                            "pma_mismatch_pages": len(audit.get("pma_mismatch_pages") or []),
                            "spec_candidates": len(d.get("spec_candidates") or [])})
        label = doc_id or "PDF"
        for cand in (d.get("spec_candidates") or [])[:30]:
            val = str(cand.get("value") or ""); unit = str(cand.get("unit") or "")
            page_loc = f"{label} p.{cand.get('page')}"
            for key in _value_unit_keys(val, unit):
                pdf_candidates_by_value.setdefault(key, []).append(page_loc)
            _claim(claims, subject_id=target_id, claim_type="fda_pdf_spec_candidate", value=val, unit=unit or None,
                   conditions=f"doc={label}; page={cand.get('page')}; confidence={cand.get('confidence')}; review_status={cand.get('review_status')}; context={str(cand.get('context') or '')[:120]}",
                   source_id=psrc, source_url=p_url, page_or_section=page_loc, evidence_excerpt=str(cand.get("context") or "")[:400],
                   match_method="fda_pdf_regex_page_extraction", evidence_grade="C", verification_status="candidate",
                   observed_at=observed_at, conflict_status=("unresolved_document_footer_pma_conflict" if audit.get("document_integrity") != "ok" else "none"),
                   automation_origin="AUTO_NEW", source_table=f"pdf:{label}")
    # attach page citations to existing claims when value+unit matches PDF page candidates (prefer clean docs; max 6 locators)
    clean_docs = {str((d.get("document") or {}).get("doc_id")) for d in pdf_audit.get("documents") or [] if (d.get("audit") or {}).get("document_integrity") == "ok"}
    for cl in claims:
        if cl.get("page_or_section") or cl.get("match_method") == "fda_pdf_regex_page_extraction": continue
        if not str(cl.get("claim_id") or "").startswith("claim:"): continue
        ck = _value_unit_keys(cl.get("value"), cl.get("unit"))
        ck = {k for k in ck if k[0] and k[0].lower() not in ("unknown", "none", "null")}
        locs: list[str] = []
        for k in ck:
            for loc in pdf_candidates_by_value.get(k) or []:
                if loc not in locs: locs.append(loc)
        if not locs: continue
        clean = [x for x in locs if x.split(" p.")[0] in clean_docs]
        chosen = clean or locs
        uniq = list(dict.fromkeys(chosen))[:6]
        if uniq:
            cl["page_or_section"] = "; ".join(uniq)
            cl["citation_match_method"] = "pdf_spec_candidate_value_unit_match"
    pat_rows = reference.get("bulk_patent_assignee") or []
    if pat_rows:
        _claim(claims, subject_id=target_id, claim_type="patent_assignee_index_count", value=len(pat_rows), unit="rows", conditions="company/assignee-level patent index rows (organization match); not product-application confirmation; candidate only", source_id="S10" if "S10" in source_map else None, source_url=None, evidence_excerpt=f"company assignee index rows={len(pat_rows)}; sample={[(r.get('patent_id'), r.get('organization')) for r in pat_rows[:3]]}"[:500], match_method="reference_patent_assignee_query", evidence_grade="C", verification_status="candidate", observed_at=observed_at, automation_origin="AUTO_EXISTING", source_table="reference_slim.bulk_patent_assignee")
    # --- research questions, report, run
    for q in dossier.get("unknowns") or []:
        qid = stable_id("question", sslug, q)
        E["ResearchQuestion"].append(_ent("ResearchQuestion", qid, question=str(q), status="open", priority="unspecified", basis="dossier unknown/gap", source_ids=[], observed_at=observed_at))
    E["ResearchReport"].append(_ent("ResearchReport", f"report:{sslug}:dossier-v0.1", title=dossier.get("title_zh") or seed.get("title_zh"), language="zh", source_path=f"docs/data/flagship/{seed.get('slug')}.json", generated_at=dossier.get("generated_at") or generated_at, coverage="initial dossier; contract projection", source_ids=[], automation_origin="AGENT_RESEARCH"))
    # --- coverage matrix merge
    coverage: list[dict[str, Any]] = []
    cov_map: dict[str, dict[str, Any]] = {}
    def _add_cov(item: dict[str, Any]) -> None:
        src = str(item.get("source") or "unknown"); st = str(item.get("status") or "unknown")
        status = st if st in COVERAGE_STATUSES else (
            "found" if "connected_with" in st or ("result" in st and "not_yet" not in st) else ("no_data" if "no_direct" in st or "manual" in st else ("inaccessible" if "partial" in st else ("not_connected" if ("not_connected" in st or "not_yet" in st) else "failed"))))
        row = {"source": src, "status": status, "result_count": item.get("result_count"), "result_summary": item.get("result") or item.get("note"), "last_updated": item.get("last_updated") or item.get("updated"), "error_reason": item.get("error_reason") if status in ("failed","inaccessible") else None, "automation_origin": item.get("automation_origin") or _origin(item.get("origin")) if item.get("origin") else item.get("automation_origin") or "AUTO_EXISTING"}
        cov_map[src] = row
    for item in collection.get("coverage") or []: _add_cov(item)
    legacy_conflicts: list[dict[str, Any]] = []
    live_ref_sources = [v for v in cov_map.values() if str(v.get("source") or "").startswith("reference_slim.")]
    live_radar_sources = [v for v in cov_map.values() if str(v.get("source") or "").startswith("radar.db.")]
    for item in dossier.get("coverage_matrix") or []:
        if not isinstance(item, dict): continue
        src_txt = str(item.get("source") or "")
        superseded = ("reference_slim" in src_txt and live_ref_sources) or ("MedRadar radar.db" in src_txt and live_radar_sources)
        if superseded:
            legacy_conflicts.append({"topic": "dossier v0.1 coverage vs live query", "detail": f"legacy dossier coverage row '{src_txt}' ({item.get('status')}: {item.get('result')}) is superseded by live snapshot rows; live counts retained, legacy statement preserved here rather than silently merged."})
            continue
        _add_cov({"source": item.get("source"), "status": item.get("status"), "result": item.get("result"), "updated": None, "automation_origin": _origin(item.get("origin") or "existing_medradar")})
    if section_audit.get("section_count"):
        cov_map["reference_slim.fda_document_section"] = {"source": "reference_slim.fda_document_section", "status": "found", "result_count": section_audit.get("section_count"), "result_summary": f"usable={len(section_audit.get('usable_section_ids') or [])}; quarantined={len(section_audit.get('quarantined_section_ids') or [])}", "last_updated": None, "error_reason": None, "automation_origin": "AUTO_EXISTING"}
    coverage = sorted(cov_map.values(), key=lambda x: x["source"])
    conflicts = list(dossier.get("conflicts") or []) + legacy_conflicts
    # --- run entity
    run_entity = dict(run or {})
    run_entity.setdefault("id", stable_id("run", sslug, generated_at))
    run_entity["type"] = "ResearchRun"; run_entity.setdefault("product_id", product_id); run_entity.setdefault("status", "built"); run_entity.setdefault("started_at", generated_at); run_entity.setdefault("finished_at", generated_at); run_entity.setdefault("stages", []); run_entity.setdefault("inputs", collection.get("inputs") or {})
    run_entity["entity_counts"] = {k: len(v) for k, v in E.items() if v}
    E["ResearchRun"].append(run_entity)
    # --- automation summary
    auto: dict[str, int] = {k: 0 for k in ALLOWED_ORIGINS}
    for s in E["SourceDocument"]: auto[s.get("automation_origin") or "UNKNOWN"] = auto.get(s.get("automation_origin") or "UNKNOWN", 0) + 1
    claims_auto: dict[str, int] = {k: 0 for k in ALLOWED_ORIGINS}
    for c in claims: claims_auto[c.get("automation_origin") or "UNKNOWN"] = claims_auto.get(c.get("automation_origin") or "UNKNOWN", 0) + 1
    coverage_counts: dict[str, int] = {}
    for c in coverage: coverage_counts[c["status"]] = coverage_counts.get(c["status"], 0) + 1
    contract = {"contract_version": CONTRACT_VERSION, "generated_at": generated_at, "product_id": product_id,
                "slug": sslug, "title_zh": seed.get("title_zh") or dossier.get("title_zh"), "title_en": seed.get("title_en") or dossier.get("title_en"),
                "seed": {"file": f"config/flagship/{seed.get('slug')}.json", "seed_version": seed.get("seed_version"), "notes": seed.get("notes")},
                "identity": {"target_variant_id": target_id, "product_id": prod_id, "family_id": family_id, "system_id": system_id, "manufacturer_id": manufacturer_id, "company_id": company_id, "ref": ref, "udi_di": di, "pma": pma, "product_code": ident.get("product_code")},
                "resolution": resolution or {}, "entities": E, "claims": sorted(claims, key=lambda c: c["claim_id"]),
                "relationships": sorted(rels, key=lambda r: r["id"]), "coverage_matrix": coverage,
                "automation_summary": {"sources": auto, "claims": claims_auto, "coverage": coverage_counts, "entity_types": {k: len(v) for k, v in E.items()}},
                "unknowns": list(dossier.get("unknowns") or []) or (["full BOM and internal manufacturing details not public"] if not dossier else []),
                "data_quality": {"section_audit": section_audit, "pdf_audit": pdf_summary},
                "conflicts": conflicts, "source_origin": dossier.get("source_origin") or {}}
    # keep entities sorted by id for deterministic artifacts
    for k in E: E[k] = sorted(E[k], key=lambda x: str(x.get("id")))
    contract["quality_summary"] = summarize_contract(contract)
    return contract


def _strip_volatile(obj: Any) -> Any:
    volatile = {"observed_at", "generated_at", "started_at", "finished_at", "accessed_at", "created_at", "confirmed_at"}
    if isinstance(obj, dict):
        return {k: _strip_volatile(v) for k, v in obj.items() if k not in volatile}
    if isinstance(obj, list):
        return [_strip_volatile(x) for x in obj]
    return obj


def stable_hash(contract: dict[str, Any]) -> str:
    payload = {k: contract.get(k) for k in ("contract_version","product_id","slug","identity","entities","claims","relationships","coverage_matrix","unknowns","conflicts","data_quality","quality_summary")}
    # entity ResearchRun carries volatile timestamps; exclude it from idempotence hash
    payload["entities"] = {k: [r for r in v if r.get("type") != "ResearchRun"] if isinstance(v, list) else v for k, v in (payload.get("entities") or {}).items()}
    payload = _strip_volatile(payload)
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def validate_contract(contract: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    if contract.get("contract_version") != CONTRACT_VERSION: errors.append("unexpected contract_version")
    entities = contract.get("entities") or {}
    ids: set[str] = set(); all_ids: dict[str, str] = {}
    for kind in ENTITY_TYPES:
        if kind not in entities: errors.append(f"missing entity type {kind}"); continue
        rows = entities.get(kind) or []
        if not isinstance(rows, list): errors.append(f"{kind} must be a list"); continue
        for row in rows:
            rid = str(row.get("id") or "")
            if not rid: errors.append(f"{kind}: missing id"); continue
            if rid in ids: errors.append(f"duplicate entity id {rid}")
            ids.add(rid); all_ids[rid] = kind
            if row.get("type") != kind: errors.append(f"{rid}: type mismatch")
    required_claim = ("claim_id","subject_id","claim_type","value","unit","conditions","source_id","source_url","page_or_section","evidence_excerpt","match_method","evidence_grade","verification_status","observed_at","conflict_status")
    claim_ids: set[str] = set()
    for claim in contract.get("claims") or []:
        for field in required_claim:
            if field not in claim: errors.append(f"claim {claim.get('claim_id')}: missing {field}")
        cid = str(claim.get("claim_id") or "")
        if cid in claim_ids: errors.append(f"duplicate claim {cid}")
        claim_ids.add(cid)
        if claim.get("subject_id") not in all_ids and not any(str(e.get("id")) == claim.get("subject_id") for k in ("ResearchQuestion",) for e in entities.get(k, [])):
            errors.append(f"claim {cid}: unknown subject {claim.get('subject_id')}")
        if claim.get("verification_status") not in ALLOWED_VERIFICATION: errors.append(f"claim {cid}: bad verification_status")
    source_ids = {str(r.get("id")) for r in (entities.get("SourceDocument") or []) if isinstance(r, dict)}
    for claim in contract.get("claims") or []:
        for sid in ([claim.get("source_id")] if claim.get("source_id") else []) + list(claim.get("source_ids") or []):
            if sid and source_ids and str(sid) not in source_ids:
                errors.append(f"claim {claim.get('claim_id')}: unknown source {sid}")
    for rel in contract.get("relationships") or []:
        for cid in rel.get("evidence_claim_ids") or []:
            if str(cid) not in claim_ids:
                errors.append(f"relationship {rel.get('id')}: unknown evidence_claim_id {cid}")
        if rel.get("predicate") not in ALLOWED_PREDICATES: errors.append(f"relationship {rel.get('id')}: unknown predicate {rel.get('predicate')}")
        for side in ("subject_id","object_id"):
            if rel.get(side) not in all_ids: errors.append(f"relationship {rel.get('id')}: unknown {side} {rel.get(side)}")
        if rel.get("verification_status") not in ALLOWED_VERIFICATION: errors.append(f"relationship {rel.get('id')}: bad verification_status")
    return {"ok": not errors, "errors": errors[:200], "error_count": len(errors), "counts": {"entities": len(ids), "claims": len(claim_ids), "relationships": len(contract.get("relationships") or []), "coverage": len(contract.get("coverage_matrix") or [])}}


def verify_contract(contract: dict[str, Any], seed: dict[str, Any], *, previous_hash: str | None = None) -> dict[str, Any]:
    validation = validate_contract(contract); checks: list[dict[str, Any]] = []
    E = contract.get("entities") or {}; ident = seed.get("identity") or {}; acc = seed.get("acceptance") or {}
    target_id = (contract.get("identity") or {}).get("target_variant_id")
    target = next((r for r in E.get("ProductVariant", []) if r.get("id") == target_id), None)
    def add(name: str, ok: bool, detail: str) -> None: checks.append({"name": name, "passed": bool(ok), "detail": detail})
    add("schema_valid", validation["ok"], f"{validation['error_count']} errors; {validation['counts']}")
    add("target_variant_exists", bool(target and target.get("is_target")), f"target_id={target_id}")
    # identifiers and exact target
    vals = {(i.get("identifier_type"), str(i.get("value"))) for i in E.get("DeviceIdentifier", []) if i.get("belongs_to_variant_id") == target_id}
    req_ids = acc.get("required_identifiers") or {}
    missing = [f"{k}={v}" for k, v in req_ids.items() if (k if k != "ref" else "ref", str(v)) not in vals and (("ref" if k == "ref" else k), str(v)) not in vals]
    # normalize expected types: ref, udi_di, pma, product_code
    id_ok = all(any((t == k and str(v) == str(req)) for t, v in vals) for k, req in req_ids.items())
    add("exact_identifiers", id_ok, f"target identifiers={sorted(vals)}; required={req_ids}")
    # 31mm vs 35mm and NAV separation
    target_brand = str(target.get("brand_name") or "") if target else ""
    forbidden = acc.get("forbidden_target_variant_terms") or []
    neg_ok = not any(str(term).casefold() in (str(target.get("label") or "") + " " + target_brand).casefold() for term in forbidden)
    size_ok = ident.get("size_mm") is None or target.get("size_mm") == ident.get("size_mm")
    other_targets = [r.get("id") for r in E.get("ProductVariant", []) if r.get("is_target") and r.get("id") != target_id]
    add("target_variant_not_nav_or_wrong_size", neg_ok and size_ok and not other_targets, f"label={target.get('label') if target else None}, size_mm={target.get('size_mm') if target else None}, forbidden={forbidden}, extra_targets={other_targets}")
    # relation requirements
    rels = contract.get("relationships") or []
    req_rels = acc.get("required_relations") or []
    present_rel = {r.get("predicate") for r in rels if r.get("subject_id") == target_id}
    miss_rel = [p for p in req_rels if p not in present_rel]
    add("required_relations", not miss_rel, f"missing={miss_rel}")
    # PMA system scope
    sys_scope = acc.get("system_scope_predicates") or []
    bad_scope = [r for r in rels if r.get("subject_id") == target_id and r.get("predicate") in sys_scope and r.get("scope") != "system"]
    pma_rel = [r for r in rels if r.get("subject_id") == target_id and r.get("predicate") == "regulated_under" and r.get("scope") == "system"]
    add("pma_system_scope", bool(pma_rel) and not bad_scope, f"pma_rels={len(pma_rel)}, bad_scope={len(bad_scope)}")
    # official docs / sources
    docs = E.get("SourceDocument", [])
    pma_req = str(ident.get("pma") or "")
    official_ok = bool(pma_req) and any((pma_req in str(s.get("title")) or pma_req in str(s.get("url"))) for s in docs)
    # dossier S04/S05 are official technical files; license metadata present in note
    add("official_document_sources", official_ok, f"{len(docs)} source documents; has PMA/official technical source={official_ok}")
    # specs with units
    specs = E.get("TechnicalSpecification", [])
    units = [s for s in specs if s.get("unit") not in (None, "")]
    if acc.get("required_spec_units"):
        add("technical_specs_with_units", len(specs) >= 3 and len(units) >= 3, f"specs={len(specs)}, with_unit={len(units)}")
    else:
        add("technical_specs_with_units", True, f"optional for this seed (specs={len(specs)}, with_unit={len(units)})")
    # trial requirements + system scope
    trial_ids = {str(t.get("nct")) for t in E.get("ClinicalTrial", []) if t.get("nct")}
    req_trials = set(acc.get("required_trials") or [])
    trial_rels = [r for r in rels if r.get("subject_id") == target_id and r.get("predicate") == "studied_in" and r.get("scope") == "system"]
    if req_trials:
        trial_ok = req_trials.issubset(trial_ids) and bool(trial_rels)
        add("trial_and_system_scope", trial_ok, f"trials={sorted(trial_ids)}; target_system_trial_relations={len(trial_rels)}")
    else:
        add("trial_and_system_scope", True, f"not required by seed; trials={sorted(trial_ids)}")
    # recall requirements
    recalls = {str(r.get("number")) for r in E.get("Recall", []) if r.get("number")}
    req_recalls = set(acc.get("required_recalls") or [])
    rec_rels = [r for r in rels if r.get("subject_id") == target_id and r.get("predicate") == "subject_of_recall" and r.get("scope") == "variant"]
    if req_recalls:
        add("recall_exact", req_recalls.issubset(recalls) and bool(rec_rels), f"recalls={sorted(recalls)}; subject_of_recall={len(rec_rels)}")
    else:
        add("recall_exact", True, f"not required by seed; recalls={sorted(recalls)}")
    # patent candidate not confirmed
    patent_confirmed = [r for r in rels if r.get("predicate") == "confirmed_patent"]
    cand_rel = [r for r in rels if r.get("subject_id") == target_id and r.get("predicate") == acc.get("candidate_patent_predicate", "candidate_patent") and r.get("verification_status") == "candidate"]
    patent_entities = E.get("Patent", [])
    if patent_entities or "candidate_patent" in (acc.get("required_relations") or []):
        add("patent_candidate_only", bool(patent_entities) and bool(cand_rel) and not patent_confirmed, f"patents={len(patent_entities)}, candidate_rels={len(cand_rel)}, confirmed_rels={len(patent_confirmed)}")
    else:
        add("patent_candidate_only", True, "no patent candidates yet; not required by seed")
    # MAUDE basis/caveat claim
    maude_claims = [c for c in contract.get("claims", []) if c.get("claim_type") in ("postmarket_maude_brand_count","maude_local_index_coverage")]
    caveat_ok = any("not a failure rate" in str(c.get("conditions") or "").casefold() or "not absence" in str(c.get("conditions") or "").casefold() or "not proof of absence" in str(c.get("conditions") or "").casefold() for c in maude_claims)
    if maude_claims or acc.get("require_maude_boundary"):
        add("maude_evidence_boundary", bool(maude_claims) and caveat_ok, f"claims={len(maude_claims)}, caveat_ok={caveat_ok}")
    else:
        add("maude_evidence_boundary", True, "no MAUDE claims yet; not required by seed")
    # section quarantine must be respected by any section-extracted claim
    quarantined = set(str(x) for x in (((contract.get("data_quality") or {}).get("section_audit") or {}).get("quarantined_section_ids") or []))
    bad_section_claims = []
    for cl in contract.get("claims") or []:
        if cl.get("match_method") != "fda_document_section_regex": continue
        m = re.search(r"section_id:(\d+)", str(cl.get("page_or_section") or ""))
        if m and m.group(1) in quarantined:
            bad_section_claims.append(cl.get("claim_id"))
    add("section_quarantine_respected", not bad_section_claims, f"quarantined={sorted(quarantined)}; violating_claims={bad_section_claims}")
    # count/claims threshold
    add("claims_present", len(contract.get("claims") or []) >= int(acc.get("min_claims") or 1), f"claims={len(contract.get('claims') or [])}")
    # idempotence (if previous hash supplied)
    current_hash = stable_hash(contract)
    if previous_hash is not None: add("idempotent_content_hash", current_hash == previous_hash, f"{current_hash[:12]} vs {previous_hash[:12]}")
    passed = sum(1 for c in checks if c["passed"])
    return {"version": "flagship-001.verify.v1", "product_id": contract.get("product_id"), "slug": contract.get("slug"), "passed": all(c["passed"] for c in checks), "checks_passed": passed, "checks_total": len(checks), "checks": checks, "content_hash": current_hash, "validation": validation}


__all__ = ["CONTRACT_VERSION","ENTITY_TYPES","ALLOWED_PREDICATES","ALLOWED_ORIGINS","ALLOWED_VERIFICATION","COVERAGE_STATUSES",
           "build_contract","validate_contract","verify_contract","stable_hash","stable_id","utc_now","slug"]
