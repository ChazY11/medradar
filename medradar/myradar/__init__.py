"""MY-RADAR-001A: explainable R&D personalization knowledge layer."""
from __future__ import annotations
from .catalogs import Catalogs, load_catalogs
from .engine import PersonalizationEngine, classify_event, personalize_event, build_feed, dedupe_events
from .profile import ProfileError, normalize_profile, default_profile, role_defaults, merge_profile
from .daily_adapter import daily_item_to_event, daily_items_to_events, build_daily_feed
from .store import ProfileStore
from .service import MyRadarService
__all__ = ["MyRadarService", "ProfileStore", "daily_item_to_event", "daily_items_to_events", "build_daily_feed", "Catalogs", "load_catalogs", "PersonalizationEngine", "classify_event", "personalize_event", "build_feed", "dedupe_events", "ProfileError", "normalize_profile", "default_profile", "role_defaults", "merge_profile"]
__version__ = "my-radar-001a.v1"
