"""器械之家首页把当天最新十条写在 `<li> … <h5>标题</h5>` 里，链接是空的 `<a>`。

`_ANCHOR` 只认「文字直接在 `<a>` 里」的「精选」卡片，于是 2026-12-18 实测只读到 3 条旧闻，
当天的 id 3786「美敦力CEO：加大并购」一条都没进来。这两种写法都要读，列表条目排在前面。
"""
from medradar.intelligence.events import cn_media

LIST_ITEM = ('<li class="flex-row"><a href="/Font/index/detailPage.html?id={id}" target="_blank"></a>'
             '<div class="right-content flex-column"><h5>{title}</h5><p>5小时前</p></div></li>')

CARD = ('<div class="card"><a target="_blank" class="mask" '
        'href="/Font/index/detailPage.html?id={id}">{title}</a></div>')

PAGE = "".join((
    '<ul class="news-list">',
    LIST_ITEM.format(id="3786-142", title="美敦力CEO：加大并购"),
    LIST_ITEM.format(id="3784-19", title="威高骨科&#65292;有大动作\u200b"),
    '</ul>',
    CARD.format(id="3763-19", title="器械巨头，总部裁员304人"),
    # 导航里的 `<h5>` 不是新闻：它在 `<li>` 里，但链接不是文章详情页
    '<li><a href="https://www.qixieke.com/Font/index/aboutUs.html">关于我们</a>'
    '<h5>热词搜索</h5></li>',
))


def _articles(monkeypatch, page=PAGE, **kwargs):
    monkeypatch.setattr(cn_media, "fetch_html", lambda url, **_kw: page)
    return cn_media.list_articles("cn_qixieke", **kwargs)


def test_list_items_behind_empty_anchors_are_read_and_come_first(monkeypatch):
    articles = _articles(monkeypatch)
    titles = [article["title"] for article in articles]
    assert "美敦力CEO：加大并购" in titles, titles
    assert titles[0] == "美敦力CEO：加大并购"
    assert "器械巨头，总部裁员304人" in titles


def test_list_item_title_is_cleaned_and_gets_its_own_link(monkeypatch):
    articles = _articles(monkeypatch)
    by_title = {article["title"]: article["url"] for article in articles}
    assert by_title["威高骨科，有大动作"] == "https://www.qixieke.com/Font/index/detailPage.html?id=3784-19"
    assert "\u200b" not in "".join(by_title)


def test_a_heading_outside_the_news_list_is_not_an_article(monkeypatch):
    titles = [article["title"] for article in _articles(monkeypatch)]
    assert "热词搜索" not in titles
    assert all("aboutUs" not in article["url"] for article in _articles(monkeypatch))


def test_limit_still_caps_the_result(monkeypatch):
    assert len(_articles(monkeypatch, limit=2)) == 2


def test_the_days_lead_is_classified(monkeypatch):
    events = cn_media.lead_events(_articles(monkeypatch), fetch_dates=False)
    kinds = {(event.title, event.event_type) for event in events}
    assert ("美敦力CEO：加大并购", "acquisition") in kinds
