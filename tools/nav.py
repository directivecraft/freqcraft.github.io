#!/usr/bin/env python3
"""freqcraft.app navigation: ONE list, written into every page.

    python tools/nav.py           write the nav into every page
    python tools/nav.py --check   verify every page; exit 1 on any failure

Only the text between these marker pairs is replaced:
    <!-- NAV:HEADER START --> ... <!-- NAV:HEADER END -->   (inside <header>)
    <!-- NAV:FOOTER START --> ... <!-- NAV:FOOTER END -->   (inside <footer>)
Nothing else in a page is generated. Styles live in assets/nav.css.
Python 3, standard library only.
"""
import html.parser
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Turn on the day StrobeCraft's Play listing is live (spec section 14).
STROBECRAFT_PLAY_LIVE = False

FREQCRAFT_PLAY = "https://play.google.com/store/apps/details?id=com.directivecraft.freqcraft"
STROBECRAFT_PLAY = "https://play.google.com/store/apps/details?id=com.directivecraft.strobecraft"

HOME = "/"

# THE list. Rows in order; each link is (label, url).
ROWS = [
    {
        "app": "FreqCraft",
        "aria": "FreqCraft pages",
        "links": [
            ("Story", "/story/"),
            ("Protocol", "/protocol/"),
            ("Support", "/support/"),
            ("Privacy", "/privacy/"),
            ("BWGen", "/alternatives/brainwave-generator"),
        ],
        "play": FREQCRAFT_PLAY,
    },
    {
        "app": "StrobeCraft",
        "aria": "StrobeCraft pages",
        "links": [
            ("StrobeCraft", "/strobecraft/"),
            ("Privacy", "/strobecraft/privacy/"),
        ],
        "play": STROBECRAFT_PLAY if STROBECRAFT_PLAY_LIVE else None,
    },
]

# url -> file. The 8 pages.
PAGES = {
    "/": "index.html",
    "/story/": "story/index.html",
    "/protocol/": "protocol/index.html",
    "/support/": "support/index.html",
    "/privacy/": "privacy/index.html",
    "/alternatives/brainwave-generator": "alternatives/brainwave-generator/index.html",
    "/strobecraft/": "strobecraft/index.html",
    "/strobecraft/privacy/": "strobecraft/privacy/index.html",
}

MARK = {
    "header": ("<!-- NAV:HEADER START -->", "<!-- NAV:HEADER END -->"),
    "footer": ("<!-- NAV:FOOTER START -->", "<!-- NAV:FOOTER END -->"),
}


def render(where, page, indent):
    """The block for one page. where = 'header' or 'footer'."""
    pad = " " * indent
    out = [f'{pad}<div class="navrows">']
    for i, row in enumerate(ROWS):
        items = []
        # Footer only: the footer has no brand link, so on every page but Home
        # the FreqCraft row starts with Home (as the footers did before).
        if where == "footer" and i == 0 and page != HOME:
            items.append(f'<a href="{HOME}">Home</a>')
        for label, url in row["links"]:
            if url == page:
                items.append(f'<span class="here" aria-current="page">{label}</span>')
            else:
                items.append(f'<a href="{url}">{label}</a>')
        if where == "header" and row["play"]:
            items.append(
                f'<a class="play" href="{row["play"]}" target="_blank" '
                f'rel="noopener noreferrer">Get it &rsaquo;</a>'
            )
        out.append(f'{pad}  <nav class="navrow" aria-label="{row["aria"]}">')
        out.append(f'{pad}    <span class="navlabel">{row["app"]}</span>')
        out.append(f'{pad}    <span class="navlinks">')
        for it in items:
            out.append(f"{pad}      {it}")
        out.append(f"{pad}    </span>")
        out.append(f"{pad}  </nav>")
    out.append(f"{pad}</div>")
    return "\n".join(out)


def block_re(where):
    a, b = (re.escape(m) for m in MARK[where])
    return re.compile(rf"([ \t]*){a}.*?{b}", re.S)


def write():
    for page, rel in PAGES.items():
        path = ROOT / rel
        text = path.read_text(encoding="utf-8")
        for where in ("header", "footer"):
            rx = block_re(where)
            found = rx.findall(text)
            if len(found) != 1:
                sys.exit(f"{rel}: expected one {where} marker pair, found {len(found)}")

            def repl(m, where=where):
                ind = m.group(1)
                a, b = MARK[where]
                return f"{ind}{a}\n{render(where, page, len(ind))}\n{ind}{b}"

            text = rx.sub(repl, text)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {rel}")


class Scan(html.parser.HTMLParser):
    """Collects links and aria-current spans inside <header> and <footer>,
    split into what is inside the NAV markers and what is outside."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.zone = None      # 'header' / 'footer' while inside one
        self.depth = 0
        self.in_block = False
        self.found = {z: {"links": [], "current": [], "extra": [], "brand": [], "navs": []}
                      for z in ("header", "footer")}
        self.span_stack = []

    def handle_comment(self, data):
        d = data.strip()
        if d.startswith("NAV:") and d.endswith("START"):
            self.in_block = True
        elif d.startswith("NAV:") and d.endswith("END"):
            self.in_block = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("header", "footer") and self.zone is None:
            self.zone, self.depth = tag, 0
        if self.zone is None:
            return
        if tag == self.zone:
            self.depth += 1
        f = self.found[self.zone]
        if tag == "a":
            href = a.get("href", "")
            if self.in_block:
                f["links"].append((href, a))
            elif "brand" in (a.get("class") or "").split():
                f["brand"].append(href)
        elif tag == "span" and self.in_block and a.get("aria-current") == "page":
            self.span_stack.append([])
            return
        elif tag == "nav" and self.in_block:
            f["navs"].append(a.get("aria-label"))
        if tag == "span":
            self.span_stack.append(None)

    def handle_data(self, data):
        if self.span_stack and self.span_stack[-1] is not None:
            self.span_stack[-1].append(data)

    def handle_endtag(self, tag):
        if self.zone is None:
            return
        if tag == "span" and self.span_stack:
            top = self.span_stack.pop()
            if top is not None:
                self.found[self.zone]["current"].append("".join(top).strip())
        if tag == self.zone:
            self.depth -= 1
            if self.depth == 0:
                self.zone = None


def check():
    fails = []
    all_urls = set(PAGES)
    label_of = {url: lab for row in ROWS for lab, url in row["links"]}
    plays = {FREQCRAFT_PLAY} | ({STROBECRAFT_PLAY} if STROBECRAFT_PLAY_LIVE else set())
    for page, rel in PAGES.items():
        path = ROOT / rel
        if not path.exists():
            fails.append(f"{rel}: missing")
            continue
        text = path.read_text(encoding="utf-8")
        for where in ("header", "footer"):
            blocks = block_re(where).findall(text)
            if len(blocks) != 1:
                fails.append(f"{rel}: needs exactly one {where} marker pair")
                continue
            expected = f"{MARK[where][0]}\n{render(where, page, 0)}\n{MARK[where][1]}"
            if _norm(block_re(where).search(text).group(0)) != _norm(expected):
                fails.append(f"{rel}: {where} block is stale; run python tools/nav.py")
        s = Scan()
        s.feed(text)
        want = all_urls - {page}
        sets = {}
        for where in ("header", "footer"):
            f = s.found[where]
            internal = [h for h, a in f["links"] if h.startswith("/")]
            external = [h for h, a in f["links"] if not h.startswith("/")]
            got = set(internal)
            if where == "header":
                # The brand at top left is the Home link.
                if f["brand"] != [HOME]:
                    fails.append(f"{rel}: header brand must be one link to {HOME}, found {f['brand']}")
                # On Home it points at the page itself (as it always has); not counted there.
                if page != HOME:
                    got |= set(f["brand"])
                bad_ext = [h for h in external if h not in plays]
                if bad_ext:
                    fails.append(f"{rel}: header extra links not allowed: {bad_ext}")
                if sorted(external) != sorted(plays):
                    fails.append(f"{rel}: header Get it links {external}, want {sorted(plays)}")
            else:
                if external:
                    fails.append(f"{rel}: footer nav has external links: {external}")
            dups = [h for h in internal if internal.count(h) > 1]
            if dups:
                fails.append(f"{rel}: {where} repeats links {sorted(set(dups))}")
            if got != want:
                fails.append(f"{rel}: {where} links {sorted(got)} != all pages minus itself "
                             f"(missing {sorted(want - got)}, extra {sorted(got - want)})")
            cur = f["current"]
            if page == HOME:
                if cur:
                    fails.append(f"{rel}: {where} has a current item on Home: {cur}")
            elif cur != [label_of[page]]:
                fails.append(f"{rel}: {where} current items {cur}, want exactly [{label_of[page]!r}]")
            if f["navs"] != [r["aria"] for r in ROWS]:
                fails.append(f"{rel}: {where} rows {f['navs']}, want {[r['aria'] for r in ROWS]}")
            sets[where] = got
        if sets.get("header") != sets.get("footer"):
            fails.append(f"{rel}: header set != footer set")
        print(f"{'FAIL' if any(x.startswith(rel + ':') for x in fails) else 'ok  '} {page:40} "
              f"header {len(sets.get('header', ()))} footer {len(sets.get('footer', ()))} "
              f"current {s.found['header']['current'] or '-'}")
    if fails:
        print("\nFAILURES:")
        for x in fails:
            print("  " + x)
        return 1
    print(f"\nPASS: {len(PAGES)} pages; header = footer = all pages minus itself; "
          f"StrobeCraft Get it {'ON' if STROBECRAFT_PLAY_LIVE else 'OFF'}")
    return 0


def _norm(s):
    return "\n".join(line.strip() for line in s.strip().splitlines())


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        sys.exit(check())
    elif not sys.argv[1:]:
        write()
    else:
        sys.exit(__doc__)
