"""器械之家列表页的标题在 `<p>` 里，旧正则只认纯文本，于是一半标题看不见。

实测（2026-12-18，https://www.qixieke.com/ 首页）：34 个指向详情页的链接里 9 条真的有标题，
旧 `(?P<text>[^<]{8,80})` 只取到 3 条，`list_articles` 产出 3 条 / 1 个事件；改成取锚点内文后
9 条 / 3 个事件（多出 `licensing` 的校企联合实验室与 `acquisition` 的并购）。

这里用固定的 HTML 片段锁住三件事：标签内的文字要取到、实体要还原、只有图片的锚点不产出文章。
"""
from medradar.intelligence.events import cn_media

BASE = "https://www.qixieke.com"

PAGE = (
    '<a href="/Font/index/detailPage.html?id=1-1"><p>佗道医疗牵手南京大学，成立校企联合实验室</p></a>'
    '<a href="/Font/index/detailPage.html?id=2-2">A &amp; B 医疗 &#21307;&#30103;&#22120;&#26800; 完成收购</a>'
    '<a href="/Font/index/detailPage.html?id=3-3"><img src="/Upload/a.png" alt=""></a>'
    '<a href="/Font/index/detailPage.html?id=4-4"><p>短标题</p></a>'
    '<a href="https://beian.miit.gov.cn/">苏ICP备2021034345号</a>'
    '<a href="/Font/index/detailPage.html?id=1-1"><p>佗道医疗牵手南京大学，成立校企联合实验室</p></a>'
)


def _articles(monkeypatch):
    monkeypatch.setattr(cn_media, "fetch_html", lambda url, **kw: PAGE)
    return cn_media.list_articles("cn_qixieke", limit=40)


def test_anchor_text_inside_tags_is_extracted(monkeypatch):
    titles = [a["title"] for a in _articles(monkeypatch)]
    assert "佗道医疗牵手南京大学，成立校企联合实验室" in titles


def test_entities_are_decoded_in_anchor_titles(monkeypatch):
    titles = [a["title"] for a in _articles(monkeypatch)]
    # `&amp;` 与数字实体（&#21307;&#30103;&#22120;&#26800; = 医疗器械）都要还原，否则中文词识别与分类都会漏。
    assert "A & B 医疗 医疗器械 完成收购" in titles


def test_image_only_and_short_anchors_are_dropped(monkeypatch):
    titles = [a["title"] for a in _articles(monkeypatch)]
    assert "短标题" not in titles
    assert all(title.strip() for title in titles)


def test_non_article_links_and_duplicate_titles_are_dropped(monkeypatch):
    articles = _articles(monkeypatch)
    assert len(articles) == 2
    assert all("/detailPage.html" in a["url"] for a in articles)
    assert all(a["url"].startswith(BASE) for a in articles)


def test_recovered_title_becomes_a_licensing_event():
    events = cn_media.lead_events([{
        "site_id": "cn_qixieke",
        "title": "佗道医疗牵手南京大学，成立校企联合实验室",
        "url": BASE + "/Font/index/detailPage.html?id=1-1",
        "label": "器械之家",
    }], fetch_dates=False)
    assert [event.event_type for event in events] == ["licensing"]
    # 列表页没有时间：不许拿今天顶上，日期与相位必须留空。
    assert events[0].event_date is None
    assert events[0].event_date_precision == "unknown"


def test_an_escaped_tag_stays_text_instead_of_being_stripped(monkeypatch):
    page = '<a href="/Font/index/detailPage.html?id=9-9">器械&lt;b&gt;标记&lt;/b&gt;说明</a>'
    monkeypatch.setattr(cn_media, "fetch_html", lambda url, **kw: page)
    titles = [a["title"] for a in cn_media.list_articles("cn_qixieke", limit=40)]
    # 实体还原之前不能先删标签，否则 `&lt;b&gt;` 会被当成真标签删掉，标题被吃掉一截。
    assert titles == ["器械<b>标记</b>说明"]
