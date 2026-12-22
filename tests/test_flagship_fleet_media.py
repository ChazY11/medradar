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