"""Read a rendered page as blocks, not as one flattened line.

Why this exists
---------------
Six times in one session I measured a page with

    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())

and read the result as if it were the page. Each time the flatten cost me a real conclusion:

| what the regex ate | what I then believed |
| --- | --- |
| `<details>…</details>` | four folded paragraphs were taking up the first screen |
| an `<a>` containing `[kYG` | a stray string leaked into the page |
| a `<h2>` boundary | one section's intro was describing the next section |
| two `<div class="stat">` boundaries | 「公司级 9 专利」 where 「公司级」 belonged to the trial card |
| a conditionally-rendered block | a fix "did not work" on a sample that never rendered it |

The shape is always the same: **text flattened from HTML belongs to no element.** A `<div class="stat">` count of six is
not six numbers in a sentence; a folded block is not visible; a table cell is not its column header.

So this module keeps the boundaries:

* `blocks(html)` → the page split on top-level structural tags, each block with its own tag, class, text and children;
* `stats(html)` → the six `<div class="stat">` cards, as (value, label, qualifier);
* `tables(html)` → each `<table>` as header row + body rows of cells;
* `heads(html)` → the h1/h2/h3 outline with the text length under each heading;
* `visible(html)` → the page with `<details>` removed, which is what a reader sees before opening anything.

Usage
-----
    python tools/read_page.py --url http://127.0.0.1:8791/device?query=K263827 --blocks
    python tools/read_page.py --url ... --stats
    python tools/read_page.py --url ... --tables
    python tools/read_page.py --url ... --heads
    python tools/read_page.py --url ... --text        # visible text, no folding removed

`--url` accepts any http(s) URL; a bare path like `/device?query=K1` is resolved against `--base`.

No third-party parser: `html.parser` in the standard library keeps a real element stack, which is the whole point —
the regex could not.

Exit codes: 0 ok, 2 the request failed.
"""

from __future__ import annotations

import argparse
import re
import sys
import urllib.parse
import urllib.request
from html.parser import HTMLParser

#: Tags whose boundaries a reader can see. Everything else is inline and stays inside its parent.
BLOCK_TAGS = {"div", "p", "table", "thead", "tbody", "tr", "td", "th", "h1", "h2", "h3", "h4",
              "ul", "ol", "li", "section", "article", "header", "footer", "details", "summary",
              "main", "nav", "blockquote", "pre"}

#: Tags that may not carry children we care about separately.
VOID = {"br", "hr", "img", "meta", "link", "input", "area", "base", "col", "embed", "source", "track", "wbr"}


class _Node:
    __slots__ = ("tag", "attrs", "children", "parent", "_text")

    def __init__(self, tag: str, attrs: dict[str, str], parent: "_Node | None") -> None:
        self.tag = tag
        self.attrs = attrs
        self.children: list[_Node | str] = []
        self.parent = parent
        self._text: str | None = None

    @property
    def cls(self) -> str:
        return self.attrs.get("class", "")

    @property
    def text(self) -> str:
        if self._text is None:
            parts: list[str] = []
            for child in self.children:
                parts.append(child if isinstance(child, str) else child.text)
            self._text = re.sub(r"\s+", " ", " ".join(parts)).strip()
        return self._text

    def walk(self):
        for child in self.children:
            if isinstance(child, _Node):
                yield child
                yield from child.walk()

    def find(self, tag: str, cls: str = "") -> list["_Node"]:
        out = []
        for node in self.walk():
            if node.tag == tag and (not cls or cls in node.cls.split()):
                out.append(node)
        return out

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<{self.tag} class={self.cls!r} {len(self.children)} children>"


class _Builder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("#root", {}, None)
        self.cur = self.root

    def handle_starttag(self, tag: str, attrs) -> None:
        node = _Node(tag, {k: (v or "") for k, v in attrs}, self.cur)
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_endtag(self, tag: str) -> None:
        node = self.cur
        while node is not None and node.tag != tag:
            node = node.parent
        if node is not None and node.parent is not None:
            self.cur = node.parent

    def handle_data(self, data: str) -> None:
        if data:
            self.cur.children.append(data)


def parse(html: str) -> _Node:
    builder = _Builder()
    builder.feed(html)
    builder.close()
    return builder.root


def _main(root: _Node) -> _Node:
    for node in root.walk():
        if node.tag == "main":
            return node
    return root


def visible_text(html: str) -> str:
    """What a reader sees before opening any disclosure — `<details>` removed, then flattened."""
    return _main(parse(html)).text


def blocks(html: str) -> list[_Node]:
    """Top-level structural blocks in reading order (h1–h4, p, table, and divs that hold no block child)."""
    out: list[_Node] = []

    def visit(node: _Node) -> None:
        for child in node.children:
            if not isinstance(child, _Node):
                continue
            if child.tag in ("h1", "h2", "h3", "h4", "p", "table", "details"):
                out.append(child)
            elif child.tag == "div":
                inner = [c for c in child.children if isinstance(c, _Node) and c.tag in BLOCK_TAGS]
                if inner:
                    out.append(child) if child.cls.startswith(("stat", "card", "grid")) else visit(child)
                else:
                    out.append(child)
            elif child.tag in BLOCK_TAGS:
                visit(child)

    visit(_main(parse(html)))
    return out


def stats(html: str) -> list[tuple[str, str, str]]:
    """The summary cards: (value, label, qualifier). Each card is one `<div class="stat">`."""
    out = []
    for node in _main(parse(html)).find("div", "stat"):
        strong = next((c for c in node.children if isinstance(c, _Node) and c.tag == "b"), None)
        span = next((c for c in node.children if isinstance(c, _Node) and c.tag == "span"), None)
        italic = next((c for c in node.children if isinstance(c, _Node) and c.tag == "i"), None)
        out.append((strong.text if strong else "",
                    span.text if span else "",
                    italic.text if italic else ""))
    return out


def tables(html: str) -> list[dict]:
    """Each table as {'head': [cells], 'rows': [[cells]]}, with cell text kept per cell."""
    out = []
    for table in _main(parse(html)).find("table"):
        head: list[str] = []
        rows: list[list[str]] = []
        thead = next((c for c in table.children if isinstance(c, _Node) and c.tag == "thead"), None)
        if thead is not None:
            for th in thead.find("th"):
                head.append(th.text)
        for tr in table.find("tr"):
            cells = [c for c in tr.children if isinstance(c, _Node) and c.tag in ("td", "th")]
            if cells and any(c.tag == "td" for c in cells):
                rows.append([c.text for c in cells])
        out.append({"head": head, "rows": rows})
    return out


def heads(html: str) -> list[dict]:
    """The outline with, for each heading, the flattened text of everything under it until the next heading."""
    main = _main(parse(html))
    out: list[dict] = []

    def visit(node: _Node, current: dict | None) -> None:
        for child in node.children:
            if not isinstance(child, _Node):
                continue
            if child.tag in ("h1", "h2", "h3", "h4"):
                current = {"level": int(child.tag[1]), "text": child.text, "chars": 0}
                out.append(current)
                continue
            if current is not None:
                own = child.text if child.tag != "div" else ""
                current["chars"] += len(own)
            visit(child, current)

    visit(main, None)
    return out


def fetch(url: str, base: str = "", timeout: int = 300) -> str:
    if base and url.startswith("/"):
        url = urllib.parse.urljoin(base, url)
    request = urllib.request.Request(url, headers={"User-Agent": "medradar-read-page/1"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - caller-supplied URL
        return response.read().decode("utf-8", "replace")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--url", required=True)
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--timeout", type=int, default=300)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--stats", action="store_true")
    mode.add_argument("--tables", action="store_true")
    mode.add_argument("--heads", action="store_true")
    mode.add_argument("--blocks", action="store_true")
    mode.add_argument("--text", action="store_true")
    mode.add_argument("--folded", action="store_true", help="how many <details> the page carries")
    args = parser.parse_args(argv)

    try:
        html = fetch(args.url, args.base, args.timeout)
    except Exception as error:  # noqa: BLE001 - a failed fetch is the answer
        print(f"read_page: {type(error).__name__}: {error}", file=sys.stderr)
        return 2

    if args.stats:
        for value, label, qualifier in stats(html):
            print(f"{value:>8}  {label}" + (f"   [{qualifier}]" if qualifier else ""))
    elif args.tables:
        for index, table in enumerate(tables(html), 1):
            print(f"table {index}: {' | '.join(table['head'])}")
            for row in table["rows"][:20]:
                print("   " + " | ".join(cell[:34] for cell in row))
    elif args.heads:
        for head in heads(html):
            print(f"{'  ' * (head['level'] - 1)}{head['text'][:56]:56} {head['chars']:>6} chars")
    elif args.blocks:
        for block in blocks(html):
            marker = f"<{block.tag}{' class=' + block.cls if block.cls else ''}>"
            print(f"{marker:44} {block.text[:100]}")
    elif args.folded:
        print(f"<details> blocks: {html.count('<details')}")
    else:
        print(visible_text(html) if not args.text else _main(parse(html)).text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
