"""Load the versioned MY-RADAR taxonomy catalogs (pure stdlib)."""
from __future__ import annotations
import hashlib, json, re, unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

DEFAULT_CONFIG_DIR = Path(__file__).resolve().parents[2] / 'config' / 'my_radar'
SHORT_CONTEXT = {
    'AI': re.compile(r'(?i)(artificial intelligence|machine learning|人工智能|机器学习|算法|模型|影像|辅助诊断|deep learning|neural network)'),
    'RF': re.compile(r'(?i)(射频|radiofrequency|radio frequency|ablation|消融)'),
    'CT': re.compile(r'(?i)(computerized tomography|computed tomography|计算机断层|断层|影像)'),
    'US': re.compile(r'(?i)(ultrasound|超声|echocard|ultrason)'),
    'EP': re.compile(r'(?i)(electrophysiology|电生理|ablation|消融)'),
}

def norm(value: Any) -> str:
    text = unicodedata.normalize('NFKC', str(value or '')).strip().lower()
    return re.sub(r'\s+', ' ', text)

@lru_cache(maxsize=16384)
def _ascii_term_pattern(term: str, flags: int) -> re.Pattern[str]:
    return re.compile(r'(?<![A-Za-z0-9])' + re.escape(term) + r'(?![A-Za-z0-9])', flags)

@lru_cache(maxsize=8192)
def _has_cjk(term: str) -> bool:
    return bool(re.search(r'[\u4e00-\u9fff]', term))

@lru_cache(maxsize=8192)
def _norm_term(term: str) -> str:
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', term).strip().lower())

def _contains_term(text: str, term: str) -> bool:
    if not term:
        return False
    t = str(term).strip()
    if not t:
        return False
    upper = t.upper()
    if upper in SHORT_CONTEXT:
        return bool(_ascii_term_pattern(t, 0).search(text)) and bool(SHORT_CONTEXT[upper].search(text))
    if re.fullmatch(r'[A-Za-z0-9.&+/\-]{1,3}', t):
        return bool(_ascii_term_pattern(t, 0 if t.isupper() else re.IGNORECASE).search(text))
    if not _has_cjk(t):
        flags = 0 if (len(t) <= 4 and t.isupper()) else re.IGNORECASE
        return bool(_ascii_term_pattern(t, flags).search(text))
    return _norm_term(t) in norm(text)

class Catalogs:
    def __init__(self, root: str | Path | None = None):
        self.root = Path(root) if root else DEFAULT_CONFIG_DIR
        self.companies = self._load('companies.json').get('companies', [])
        self.domains = self._load('domains.json').get('domains', [])
        self.technologies = self._load('technologies.json').get('technologies', [])
        self.event_types = self._load('event_types.json').get('event_types', [])
        self.roles = self._load('role_templates.json').get('roles', [])
        self.products = self._load('products.json').get('products', [])
        self._merge_existing_company_register()
        self._load_product_registry()
        self.by_company = {c['canonical_company_id']: c for c in self.companies}
        self.by_domain = {d['id']: d for d in self.domains}
        self.by_tech = {t['id']: t for t in self.technologies}
        self.by_event = {e['id']: e for e in self.event_types}
        self.by_role = {r['id']: r for r in self.roles}
        self.by_product = {p['product_id']: p for p in self.products}
        self._hash = self._fingerprint()
        self.version = 'my-radar-001a.v1:' + self._hash[:12]
        self._company_aliases = self._build_company_aliases()
        self._domain_terms = self._build_domain_terms()
        self._tech_terms = self._build_tech_terms()



    def _load_product_registry(self) -> None:
        """Reuse existing product_families + product_catalog_zh for structured product-code resolution."""
        self.product_families = []
        self.product_family_by_code = {}
        self.product_family_ids = set()
        self.product_catalog_zh = {}
        families_path = self.root.parent / 'product_families.json'
        catalog_path = self.root.parent / 'product_catalog_zh.json'
        try:
            if families_path.exists():
                self.product_families = json.loads(families_path.read_text(encoding='utf-8')).get('families', [])
            if catalog_path.exists():
                self.product_catalog_zh = json.loads(catalog_path.read_text(encoding='utf-8'))
        except Exception:
            self.product_families = []; self.product_catalog_zh = {}
        for fam in self.product_families:
            if fam.get('id'):
                self.product_family_ids.add(str(fam.get('id')))
            for code in fam.get('codes') or []:
                self.product_family_by_code[str(code).upper()] = {'family_id': fam.get('id'), 'family_name_zh': fam.get('name_zh'), 'family_name_en': fam.get('name_en'), 'category': fam.get('category')}

    def resolve_product_codes(self, codes: Any) -> list[dict[str, Any]]:
        if codes is None: return []
        if isinstance(codes, str): raw = re.split(r'[\s,;/]+', codes)
        elif isinstance(codes, (list, tuple, set)): raw = [str(x) for x in codes]
        else: return []
        out = []
        for code in raw:
            c = str(code or '').strip().upper()
            if not c: continue
            fam = self.product_family_by_code.get(c) or {}
            cat = self.product_catalog_zh.get(c) if isinstance(self.product_catalog_zh, dict) else None
            out.append({'product_code': c, 'family_id': fam.get('family_id'), 'family_name_zh': fam.get('family_name_zh'), 'family_name_en': fam.get('family_name_en'), 'category': fam.get('category'), 'catalog_name_zh': (cat or {}).get('name_zh') if isinstance(cat, dict) else None, 'provenance': 'structured_product_code', 'resolved': bool(fam.get('family_id'))})
        seen = set(); uniq = []
        for item in out:
            k = item['product_code']
            if k not in seen: seen.add(k); uniq.append(item)
        return uniq
    def _merge_existing_company_register(self) -> None:
        """Reuse config/companies_device.json as an alias/company source without losing MY-RADAR time bounds."""
        path = self.root.parent / 'companies_device.json'
        if not path.exists():
            return
        try:
            raw = json.loads(path.read_text(encoding='utf-8'))
        except Exception:
            return
        key_map = {'bbraun': 'b_braun'}
        base_owner = {}
        base_by_id = {c['canonical_company_id']: c for c in self.companies}
        for c in self.companies:
            for name in [c.get('name_en'), c.get('name_zh'), c.get('canonical_company_id')] + list(c.get('aliases') or []):
                if name:
                    base_owner[norm(name)] = c['canonical_company_id']
        for rec in raw.get('companies') or []:
            key = str(rec.get('key') or '').strip()
            if not key:
                continue
            cid = key_map.get(key, key)
            incoming = [str(x) for x in (rec.get('aliases') or []) if str(x).strip()]
            if cid in base_by_id:
                target = base_by_id[cid]
                existing = {norm(x) for x in ([target.get('name_en'), target.get('name_zh'), target.get('canonical_company_id')] + list(target.get('aliases') or [])) if x}
                added = []
                for alias in incoming:
                    owner = base_owner.get(norm(alias))
                    if owner and owner != cid:
                        continue
                    if norm(alias) not in existing:
                        added.append(alias); existing.add(norm(alias))
                if added:
                    target.setdefault('aliases', []).extend(added)
                target['merged_from_companies_device'] = True
            else:
                own = {norm(x) for x in ([rec.get('name_en'), rec.get('name_zh'), cid] + incoming) if x}
                aliases = []
                for alias in incoming:
                    owner = base_owner.get(norm(alias))
                    if owner and owner != cid:
                        continue
                    if norm(alias) not in own or norm(alias) == norm(rec.get('name_en')):
                        aliases.append(alias)
                company = {'canonical_company_id': cid, 'name_zh': rec.get('name_zh') or rec.get('name_en') or cid, 'name_en': rec.get('name_en') or cid, 'aliases': list(dict.fromkeys(aliases)), 'brands': [], 'parent_company_id': None, 'relations': [], 'valid_from': None, 'valid_to': None, 'sources': ['config/companies_device.json'], 'merged_from_companies_device': True}
                self.companies.append(company); base_by_id[cid] = company
                for name in [company['name_en'], company['name_zh'], cid] + company['aliases']:
                    if name: base_owner[norm(name)] = cid
    def _load(self, name: str) -> dict[str, Any]:
        return json.loads((self.root / name).read_text(encoding='utf-8'))

    def _fingerprint(self) -> str:
        h = hashlib.sha256()
        for name in ('companies.json','domains.json','technologies.json','event_types.json','role_templates.json','products.json'):
            p = self.root / name
            if p.exists():
                h.update(name.encode()); h.update(p.read_bytes())
        register = self.root.parent / 'companies_device.json'
        if register.exists():
            h.update(b'companies_device.json'); h.update(register.read_bytes())
        for extra in ('product_families.json', 'product_catalog_zh.json'):
            ep = self.root.parent / extra
            if ep.exists():
                h.update(extra.encode()); h.update(ep.read_bytes())
        return h.hexdigest()

    def _build_company_aliases(self) -> list[tuple[str, str, str]]:
        items = []
        for c in self.companies:
            names = [c.get('name_en'), c.get('name_zh'), c.get('canonical_company_id')] + list(c.get('aliases') or [])
            for name in names:
                if name:
                    items.append((str(name), c['canonical_company_id'], 'alias'))
        items.sort(key=lambda x: -len(x[0]))
        return items

    def _build_domain_terms(self) -> list[tuple[str, str, str, str]]:
        out = []
        for d in self.domains:
            for term in [d.get('label_zh'), d.get('label_en')] + list(d.get('synonyms') or []):
                if term:
                    out.append((str(term), d['id'], d['id'], 'domain'))
            for sub in d.get('subdomains') or []:
                for term in [sub.get('zh'), sub.get('en')] + list(sub.get('terms') or []):
                    if term:
                        out.append((str(term), d['id'], sub['id'], 'subdomain'))
        out.sort(key=lambda x: -len(x[0]))
        return out

    def _build_tech_terms(self) -> list[tuple[str, str]]:
        out = []
        for t in self.technologies:
            for term in [t.get('label_zh'), t.get('label_en')] + list(t.get('synonyms') or []):
                if term:
                    out.append((str(term), t['id']))
        out.sort(key=lambda x: -len(x[0]))
        return out

    def contains(self, text: str, term: str) -> bool:
        return _contains_term(text, term)

def load_catalogs(root: str | Path | None = None) -> Catalogs:
    return Catalogs(root)
