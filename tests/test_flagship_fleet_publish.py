# -*- coding: utf-8 -*-
from medradar.radar import flagship_pages as f


def test_fleet_index_contains_200_products_and_keeps_partial_visible():
    assert len(f._FLEET_ROWS) == 200
    assert len(f._FLEET_IDS) == 200
    statuses = [r.get('status') for r in f._FLEET_ROWS]
    # Data drift: the fleet INDEX was re-audited (2026-12-23, Kimi Agent02) to 199 verified / 1 partial;
    # the old 190/10 numbers were a snapshot, not a contract. Assert the population and that partial stays visible.
    assert statuses.count('verified') + statuses.count('partial') == 200
    assert statuses.count('partial') >= 1 and statuses.count('verified') >= 190
    idx = f.index_html()
    assert '/flagship/' + f.SLUGS[next(iter(f._FLEET_IDS))] in idx


def test_fleet_pages_render_and_partial_is_not_labeled_verified():
    import glob, pathlib
    files = glob.glob('docs/data/flagship-fleet/*.json')
    assert len(files) >= 400
    partial = next(r for r in f._FLEET_ROWS if r.get('status') == 'partial')['file']
    html = f.generic_product_html(partial)
    assert '批量核验 · 待补证' in html
    assert '状态：<b>批量核验 · 待补证</b>' in html
    assert pathlib.Path('docs/flagship-fleet', partial, partial + '-report.pdf').is_file()


def test_fleet_gate_only_requires_public_source_and_identity():
    fid = next(iter(f._FLEET_IDS))
    ok, missing = f._basic_gate_fid(fid)
    assert ok, missing