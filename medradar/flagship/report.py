"""Generate a Markdown summary report from a flagship contract (no new facts invented)."""
from __future__ import annotations

from typing import Any


def build_markdown_report(contract: dict[str, Any]) -> str:
    ident = contract.get("identity") or {}
    q = contract.get("quality_summary") or {}
    lines = [f"# {contract.get('title_zh') or contract.get('slug')} · 契约摘要", ""]
    lines.append(f"- product_id: {contract.get('product_id')} · slug: {contract.get('slug')} · contract: {contract.get('contract_version')}")
    lines.append(f"- 目标变体: {ident.get('target_variant_id')} · REF: {ident.get('ref')} · UDI-DI: {ident.get('udi_di')} · PMA: {ident.get('pma')} · product_code: {ident.get('product_code')}")
    lines.append(f"- 生成时间: {contract.get('generated_at')}")
    c = q.get("counts") or {}; cs = q.get("coverage_status") or {}; cl = q.get("claims") or {}
    lines += ["", "## 数据覆盖与质量（机器摘要）", "",
              f"- 实体 {c.get('entities', 0)} · claims {c.get('claims', 0)} · relationships {c.get('relationships', 0)} · sources {c.get('sources', 0)} · coverage {c.get('coverage', 0)}",
              f"- coverage 状态: {cs}",
              f"- claim 验证状态: {cl.get('by_verification')}；证据等级: {cl.get('by_grade')}",
              f"- 自动化来源: {cl.get('by_origin')}；auto_sourced_ratio={cl.get('auto_sourced_ratio')}",
              f"- 页码/章节覆盖: {cl.get('with_page_or_section', 0)}/{c.get('claims', 0)}；有来源: {cl.get('with_source', 0)}/{c.get('claims', 0)}",
              f"- 缺口: {q.get('gaps')}"]
    lines += ["", "## 实体计数"]
    for k, v in (q.get("counts") or {}).items():
        lines.append(f"- {k}: {v}")
    lines += ["", "## 关键注册与身份"]
    for ident_ent in (contract.get("entities") or {}).get("DeviceIdentifier", []):
        lines.append(f"- {ident_ent.get('identifier_type')}: {ident_ent.get('value')} (target={ident_ent.get('is_target')})")
    lines += ["", "## 证据限制与冲突"]
    dq = contract.get("data_quality") or {}
    pdf = dq.get("pdf_audit") or []
    if pdf:
        for d in pdf:
            lines.append(f"- PDF {d.get('doc_id')} ({d.get('kind')}): pages={d.get('pages')}, integrity={d.get('integrity')}, sha256={str(d.get('sha256'))[:16]}…")
    for f in ((dq.get("section_audit") or {}).get("findings") or [])[:8]:
        lines.append(f"- data_quality {f.get('severity')} {f.get('code')}: {f.get('scope')}")
    for cf in (contract.get("conflicts") or [])[:8]:
        lines.append(f"- conflict: {cf.get('topic')}")
    unknowns = contract.get("unknowns") or []
    if unknowns:
        lines += ["", "## 未知项"]
        lines += [f"- {u}" for u in unknowns[:12]]
    lines += ["", "## 说明", "本摘要由契约机器生成，仅重述契约中的既有字段；未核验 candidate/heuristic 条目不应当作已确认事实。"]
    return chr(10).join(lines) + chr(10)


__all__ = ["build_markdown_report"]
