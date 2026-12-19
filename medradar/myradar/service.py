"""End-to-end MY-RADAR service: profile store -> daily adapter -> personalized feed."""
from __future__ import annotations
from typing import Any, Iterable, Mapping
from .catalogs import Catalogs
from .profile import normalize_profile, ProfileError
from .store import ProfileStore
from .daily_adapter import daily_items_to_events
from .engine import build_feed

class MyRadarService:
    def __init__(self, catalogs: Catalogs | None = None, store: ProfileStore | None = None):
        self.catalogs = catalogs or Catalogs()
        self.store = store
    def save_profile(self, profile: Mapping[str, Any], *, profile_id: str | None = None, actor: str = 'user', expected_revision: int | None = None) -> dict[str, Any]:
        if self.store is None: raise ProfileError('ProfileStore is not configured')
        return self.store.save(profile, profile_id=profile_id, actor=actor, expected_revision=expected_revision)
    def get_profile(self, profile_id: str) -> dict[str, Any] | None:
        if self.store is None: return None
        row = self.store.get(profile_id)
        return row['profile'] if row else None
    def preview(self, profile: Mapping[str, Any], daily_items: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
        p = normalize_profile(profile, self.catalogs)
        return build_feed(daily_items_to_events(daily_items), p, self.catalogs)
    def feed(self, profile_id: str, daily_items: Iterable[Mapping[str, Any]], *, allow_default: bool = False) -> dict[str, Any]:
        profile = self.get_profile(profile_id)
        if profile is None:
            if not allow_default: raise ProfileError(f'profile not found: {profile_id!r}')
            profile = normalize_profile({'profile_id': profile_id}, self.catalogs)
        feed = build_feed(daily_items_to_events(daily_items), profile, self.catalogs)
        feed['profile_id'] = profile_id
        feed['profile_source'] = 'default' if self.get_profile(profile_id) is None else 'stored'
        return feed
    def frontend_view(self, feed: Mapping[str, Any]) -> dict[str, Any]:
        """Stable frontend projection: counts and separated lists; never mixes discovery into personal."""
        return {'mode': feed.get('mode'), 'counts': feed.get('counts'), 'personal': feed.get('personal') or [], 'discovery': feed.get('discovery') or [], 'safety_alerts': feed.get('safety_alerts') or [], 'platform_feed': feed.get('platform_feed') or [], 'classification_version': feed.get('classification_version')}
