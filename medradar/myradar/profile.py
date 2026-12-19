"""MY-RADAR profile schema/validation/defaults (fail closed on typos)."""
from __future__ import annotations
from typing import Any, Mapping, Iterable
from .catalogs import Catalogs

class ProfileError(ValueError):
    """Raised when a profile names an unknown entity or invalid preference."""

PRIORITY_VALUES = ('must_follow', 'prioritize', 'normal', 'not_interested')

def _id_list(value: Any, allowed: set[str], field: str) -> list[str]:
    if value is None: return []
    if isinstance(value, str): value = [value]
    if not isinstance(value, (list, tuple, set)): raise ProfileError(f'{field} must be a list of IDs')
    out = []
    for item in value:
        k = str(item or '').strip()
        if not k: continue
        if k not in allowed: raise ProfileError(f'unknown {field} id: {k!r}')
        if k not in out: out.append(k)
    return out

def _keywords(value: Any, field: str) -> list[str]:
    if value is None: return []
    if isinstance(value, str): value = [value]
    if not isinstance(value, (list, tuple, set)): raise ProfileError(f'{field} must be a list of strings')
    out = []
    for item in value:
        k = str(item or '').strip()
        if not k: continue
        if len(k) > 80: raise ProfileError(f'{field} keyword longer than 80 chars')
        if k not in out: out.append(k)
    return out

def normalize_profile(profile: Mapping[str, Any] | None, catalogs: Catalogs) -> dict[str, Any]:
    """Validate and normalize a profile; unknown IDs/preferences fail closed."""
    if profile is None: profile = {}
    if not isinstance(profile, Mapping): raise ProfileError('profile must be an object')
    companies = set(catalogs.by_company); domains = set(catalogs.by_domain); techs = set(catalogs.by_tech); events = set(catalogs.by_event); products = set(catalogs.by_product); families = set(getattr(catalogs, 'product_family_ids', set())); roles = set(catalogs.by_role)
    role_id = str(profile.get('role_id') or '').strip() or None
    if role_id and role_id not in roles: raise ProfileError(f'unknown role_id: {role_id!r}')
    raw_prefs = profile.get('event_type_preferences') or {}
    if not isinstance(raw_prefs, Mapping): raise ProfileError('event_type_preferences must be an object')
    prefs = {}
    for et, val in raw_prefs.items():
        et = str(et or '').strip()
        if et not in events: raise ProfileError(f'unknown event_type id: {et!r}')
        v = str(val or '').strip()
        if v not in PRIORITY_VALUES: raise ProfileError(f'invalid priority {v!r} for {et!r}; allowed: {", ".join(PRIORITY_VALUES)}')
        prefs[et] = v
    return {'profile_id': str(profile.get('profile_id') or 'anonymous'), 'personalization_enabled': bool(profile.get('personalization_enabled', True)), 'strict_company': bool(profile.get('strict_company', True)), 'discovery_enabled': bool(profile.get('discovery_enabled', True)), 'company_ids': _id_list(profile.get('company_ids'), companies, 'company'), 'priority_company_ids': _id_list(profile.get('priority_company_ids'), companies, 'company'), 'product_ids': _id_list(profile.get('product_ids'), products, 'product'), 'product_family_ids': _id_list(profile.get('product_family_ids'), families, 'product_family'), 'domain_ids': _id_list(profile.get('domain_ids'), domains, 'domain'), 'priority_domain_ids': _id_list(profile.get('priority_domain_ids'), domains, 'domain'), 'technology_ids': _id_list(profile.get('technology_ids'), techs, 'technology'), 'priority_technology_ids': _id_list(profile.get('priority_technology_ids'), techs, 'technology'), 'keywords': _keywords(profile.get('keywords'), 'keywords'), 'not_interested_keywords': _keywords(profile.get('not_interested_keywords'), 'not_interested_keywords'), 'ignored_event_ids': _keywords(profile.get('ignored_event_ids'), 'ignored_event_ids'), 'role_id': role_id, 'event_type_preferences': prefs}

def default_profile(role_id: str | None = None, catalogs: Catalogs | None = None) -> dict[str, Any]:
    """Minimal profile: role templates remain defaults; user explicit fields stay empty."""
    cats = catalogs or Catalogs()
    role = str(role_id or '').strip() or None
    if role and role not in cats.by_role: raise ProfileError(f'unknown role_id: {role!r}')
    return normalize_profile({'role_id': role}, cats)

def role_defaults(role_id: str, catalogs: Catalogs) -> dict[str, Any]:
    if role_id not in catalogs.by_role: raise ProfileError(f'unknown role_id: {role_id!r}')
    r = catalogs.by_role[role_id]
    return {'role_id': role_id, 'label_zh': r.get('label_zh'), 'default_domains': list(r.get('default_domains') or []), 'default_technologies': list(r.get('default_technologies') or []), 'default_event_types': list(r.get('default_event_types') or []), 'priority_event_types': list(r.get('priority_event_types') or [])}

def merge_profile(base: Mapping[str, Any], overrides: Mapping[str, Any], catalogs: Catalogs) -> dict[str, Any]:
    merged = dict(base or {}); merged.update(dict(overrides or {}))
    return normalize_profile(merged, catalogs)
