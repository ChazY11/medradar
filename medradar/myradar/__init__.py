"""MY-RADAR-001A: explainable R&D personalization knowledge layer."""
from __future__ import annotations
from .catalogs import Catalogs, load_catalogs
from .engine import PersonalizationEngine, classify_event, personalize_event, build_feed, dedupe_events
from .profile import ProfileError, normalize_profile, default_profile, role_defaults, merge_profile
from .daily_adapter import daily_item_to_event, daily_items_to_events, build_daily_feed
from .store import ProfileStore
from .service import MyRadarService
from .compat_001b import prefs_001b_to_profile, profile_to_prefs_001b
__all__ = ["prefs_001b_to_profile", "profile_to_prefs_001b", "MyRadarService", "ProfileStore", "daily_item_to_event", "daily_items_to_events", "build_daily_feed", "Catalogs", "load_catalogs", "PersonalizationEngine", "classify_event", "personalize_event", "build_feed", "dedupe_events", "ProfileError", "normalize_profile", "default_profile", "role_defaults", "merge_profile"]
__version__ = "my-radar-001a.v1"
