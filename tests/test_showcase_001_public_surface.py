from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import alpha_gate, pages, showcase_pages as sp  # noqa: E402


def test_showcase_primary_nav_has_research_center_at_top_level():
    page = pages.layout(title="t", body="b", active="home")
    nav = page[page.find("<nav>"):page.find("</nav>")]
    head = nav.partition("<details")[0]
    for label in ("首页", "每日情报", "研究中心", "产品与企业"):
        assert label in head, label
    for href in ('href="/"', 'href="/daily"', 'href="/library"', 'href="/directory"'):
        assert href in head, href
    assert 'href="/library"' not in nav.partition("<details")[2]
    assert '<details class="nav-more">' in nav


def test_showcase_home_explains_product_and_links_three_real_routes():
    page = pages.landing(stats={"设备注册": 1}, examples=[("K213506", "按 K 号")])
    assert "showcase-hero" in page
    assert "医疗器械技术情报平台" in page
    assert "把医疗器械的" in page
    assert 'href="/library/D01"' in page
    assert "/discover?q=" in page
    assert 'href="/compare?q=Mindray,Philips"' in page
    # the existing evidence/tracking blocks are preserved below the new front door
    assert "查一台器械，看完它整个公开生命" in page
    assert "这几天一直在变的公司" not in page or page.find("这几天一直在变的公司") < page.find('class="hero"')


def test_directory_keeps_product_code_and_company_entries_real():
    body = sp.directory_body()
    assert "/code?code=" in body
    assert "/company?q=Medtronic" in body
    assert "/company?q=Mindray" in body
    for word in ("吻合器", "呼吸机", "起搏器", "超声外科器械"):
        assert word in body, word


def test_discover_keeps_company_and_category_context_for_general_queries():
    body = sp.discover_body("美敦力 吻合器")
    assert "美敦力" in body and "吻合器" in body
    assert "/search?q=Medtronic" in body or "/company?q=Medtronic" in body
    assert "/code?code=" in body
    other = sp.discover_body("强生 吻合器")
    assert "强生" in other and "吻合器" in other, "routing is driven by alias tables, not a demo keyword"
    empty = sp.discover_body("完全不存在的查询词")
    assert "/answer?q=" in empty and "/search?q=" in empty


def test_showcase_routes_are_registered_in_public_gate():
    assert "/directory" in alpha_gate.PUBLIC_PAGES and "/discover" in alpha_gate.PUBLIC_PAGES
    source = (ROOT / "medradar/radar/pages.py").read_text(encoding="utf-8")
    assert '@router.get("/directory"' in source
    assert '@router.get("/discover"' in source


def test_showcase_css_has_44px_mobile_targets_and_no_wide_table_escape():
    css = pages.CSS
    assert "min-height:44px" in css
    assert "@media(max-width:760px)" in css
    assert "overflow-x:auto" in css
    assert ".showcase-title" in css


def test_library_index_surfaces_flagship_reports_and_research_experience():
    from medradar.radar import library_pages
    body = library_pages.index_body()
    assert 'mr-library' in body and 'mr-library__index-hero' in body
    assert 'mr-library__flagship' in body and 'mr-library__filters' in body
    assert 'D01' in body and 'GE HealthCare 高端超声' in body
    assert 'E10' in body and 'MedRadar Research' in body
    assert 'library-tabs' not in body


def test_nav_css_is_scoped_to_header_and_never_hijacks_in_page_nav():
    css = pages.CSS
    assert "header nav{" in css
    assert ".library-toc{display:block" in css
    assert "\nnav > a{" not in css


def test_front_lead_ranks_device_safety_before_procurement_awards():
    """Read the lead lanes out of `typeRank`, not one spelling of them.

    #1851 (#0a656c40) rewrote `typeRank` from a chain of `if (type === "x") return n;`
    lines into lane lists (`[...].includes(type)`), keeping every value: product 0,
    regulatory 0.5, corporate 1, default 1.5, safety 2, patent 3. `procurement_award`
    used to be an explicit `return 1.5;` line and is now simply not in any lane, so it
    lands on the same 1.5 default. The assertions here quoted the old literal lines and
    went red on main with the behaviour unchanged - and CI on main failed six pushes in
    a row because of it. Parsing the lanes checks the order (and that a procurement
    award is not promoted out of the default lane) rather than the arrow it is written with.
    """
    import re

    from medradar.radar import front  # noqa: F401 - import proves the module still loads
    source = (ROOT / "medradar/radar/front.py").read_text(encoding="utf-8")
    start = source.index("const typeRank = (it) => {")
    body = source[start:source.index("};", start)]

    def lane(type_name: str) -> float | None:
        listed = re.search(r"\[[^\]]*\"" + type_name + r"\"[^\]]*\]\.includes\(type\)\) return ([0-9.]+);", body)
        if listed:
            return float(listed.group(1))
        single = re.search(r'type === "' + type_name + r'"\) return ([0-9.]+);', body)
        return float(single.group(1)) if single else None

    default = float(re.findall(r"return ([0-9.]+);", body)[-1])
    procurement = lane("procurement_award")
    assert procurement in (None, default), "a procurement award must not be promoted into a higher lane"
    procurement_rank = default if procurement is None else procurement
    assert default == 1.5 and procurement_rank == 1.5
    assert lane("product_launch") == 0
    assert lane("regulatory_approval") == 0.5
    assert lane("acquisition") == 1
    assert lane("safety_event") == 2
    # Safety is below a procurement award in the lead lane order, exactly as before.
    assert lane("safety_event") > procurement_rank
    assert '.front-search button{white-space:nowrap' in pages.CSS


def test_branded_404_offers_search_and_real_navigation():
    from medradar.radar.pages import not_found_page
    page = not_found_page("/this-page-does-not-exist")
    assert "这个页面没有找到" in page
    assert 'action="/search"' in page
    for href in ("/", "/library", "/directory", "/daily"):
        assert f'href="{href}"' in page
    assert "/this-page-does-not-exist" in page


def test_front_ranks_regulatory_approval_as_product_event():
    source = (ROOT / "medradar/radar/front.py").read_text(encoding="utf-8")
    assert '"regulatory_approval"' in source


def test_identifier_chips_render_di_link_not_escaped_markup():
    from types import SimpleNamespace
    from medradar.radar import pages as _pages
    ref = SimpleNamespace(di="17290015764756", labeler_duns=None, product_codes=[], gmdn_name="")
    out = _pages._identifier_chips(ref)
    assert 'href="https://accessgudid.nlm.nih.gov/devices/17290015764756"' in out
    assert "&lt;a" not in out and "<span class=\"chip\">DI <a " in out


def test_compare_entity_pairs_are_not_mixed_and_group_ratios_are_not_empty():
    from medradar.radar import pages as _pages
    entity_items = [
        {"found": True, "company_name": "A", "query": "A", "level": "entity", "devices": 10, "trials": 2, "patents": 1, "clearances": 0, "failures": 0, "papers": 0, "pma_count": None},
        {"found": True, "company_name": "B", "query": "B", "level": "entity", "devices": 20, "trials": 3, "patents": 4, "clearances": 0, "failures": 0, "papers": 0, "pma_count": None},
    ]
    verdict = _pages._compare_verdict(entity_items, [("注册设备", "devices"), ("在研试验", "trials"), ("专利", "patents")])
    assert "整个集团" not in verdict and "不评胜负" not in verdict
    groups = [
        {"found": True, "company_name": "G1（2 个法人）", "query": "G1", "level": "group", "group": object(), "group_entities": 2, "devices": 10, "clearances": 1, "failures": 2, "trials": 4, "patents": 2, "papers": None, "pma_count": None},
        {"found": True, "company_name": "G2（4 个法人）", "query": "G2", "level": "group", "group": object(), "group_entities": 4, "devices": 20, "clearances": 1, "failures": 2, "trials": 8, "patents": 4, "papers": None, "pma_count": None},
    ]
    html = _pages.compare_page(companies=groups)
    assert "平摊到每个法人" in html
    block = html[html.index("平摊到每个法人"):html.index("平摊到每个法人") + 1200]
    assert '<td class="num">5</td>' in block and '<td class="num">2</td>' in block
