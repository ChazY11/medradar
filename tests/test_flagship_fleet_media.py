import json
from pathlib import Path
from medradar.radar import flagship_pages as f

def test_fleet_media_index_has_approved_images():
    approved = 0
    for p in Path('docs/flagship-fleet').glob('*/media-index.json'):
        d = json.loads(p.read_text(encoding='utf-8'))
        if d.get('status') in ('official_image_found', 'regulatory_image_found'):
            asserts = [im.get('file') for im in (d.get('images') or []) if isinstance(im, dict)]
            assert asserts, p
            approved += 1
    assert approved >= 25

def test_fleet_media_visual_uses_assets_route():
    h = f._verified_visual('danumed-stomameter-k262038', detail=True)
    assert '/flagship/assets/media/danumed-stomameter-k262038/' in h
    assert '官方来源' in h

def test_needs_review_media_not_auto_published():
    for p in Path('docs/flagship-fleet').glob('*/media-index.json'):
        d = json.loads(p.read_text(encoding='utf-8'))
        if d.get('status') == 'needs_review':
            h = f._verified_visual(d['slug'], detail=True)
            assert '/flagship/assets/media/' not in h
            break

def _media_endpoint():
    from fastapi import APIRouter
    r = APIRouter()
    f.register(r)
    for route in r.routes:
        if getattr(route, "path", "") == "/flagship/assets/media/{slug}/{filename}":
            return route.endpoint
    raise AssertionError("media route missing")


def test_fleet_media_route_serves_a_real_asset():
    ep = _media_endpoint()
    resp = ep(slug="danumed-stomameter-k262038", filename="danumed-stomameter-k262038-official-01.jpg")
    assert resp.media_type == "image/jpeg"
    assert Path(resp.path).is_file()


def test_fleet_media_route_rejects_a_dotdot_slug():
    """`.` is allowed by the regex, so `..` used to resolve out of the slug directory.

    Measured 2026-12-22 before the fix: slug=".." + filename="ASSETS.md" resolved to
    docs/assets/ASSETS.md and passed `p.is_file()`.
    """
    import pytest
    from fastapi import HTTPException

    ep = _media_endpoint()
    for slug, filename in (("..", "ASSETS.md"), (".", "ASSETS.md"),
                           ("danumed-stomameter-k262038", ".."),
                           ("..", "..")):
        with pytest.raises(HTTPException) as exc:
            ep(slug=slug, filename=filename)
        assert exc.value.status_code == 404, (slug, filename)
