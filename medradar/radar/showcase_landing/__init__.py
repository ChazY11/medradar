"""SHOWCASE-001: isolated, manifest-backed commercial landing page.

Integration imports ``render_page``, ``LandingLinks``, ``asset_path`` and
``case_payload`` without importing FastAPI or opening a production database.
"""
from .data import LandingLinks, case_payload, library_snapshot
from .page import asset_media_type, asset_path, render_page

__all__ = [
    "LandingLinks",
    "asset_media_type",
    "asset_path",
    "case_payload",
    "library_snapshot",
    "render_page",
]
