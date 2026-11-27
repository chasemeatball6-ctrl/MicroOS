"""MOS Browser: a lightweight text-mode web reader.

A full graphical browser engine (Chromium/WebKit) does not fit the Pi Zero
2 W's 512 MB together with MicroOS, so MOS Browser fetches pages itself and
renders a readable view: headings, paragraphs, lists, links (tappable),
preformatted text and image placeholders.  No JavaScript.  Needs internet.
"""
import html
import re
import threading
import urllib.parse
import urllib.request
from html.parser import HTMLParser

import pygame

from ..core import util
from ..launcher.appbase import App as BaseApp

BLOCK = {"p", "div", "section", "article", "header", "footer", "main", "nav", "table", "tr", "form", "blockquote", "figure", "dl"}
SKIP = {"script", "style", "noscript", "svg", "template", "iframe", "head"}


class Reader(HTMLParser):
    """Turns HTML into a list of blocks: (kind, [(text, href)])."""

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.blocks = []
        self.cur = []
        self.kind = "p"
        self.href = None
        self.skip = 0
        self.pre = 0
        self.title = ""
        self.in_title = False

    def flush(self, kind=None):
        text = "".join(t for t, _ in self.cur).strip()
        if text:
            self.blocks.append((self.kind, self._merge(self.cur)))
        self.cur = []
        self.kind = kind or "p"

    @staticmethod
    def _merge(runs):
        out = []
        for t, h in runs:
            if out and out[-1][1] == h:
                out[-1] = (out[-1][0] + t, h)
            else:
                out.append((t, h))
        return out

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in SKIP:
            self.skip += 1
            if tag == "head":
                pass
            return
        if tag == "title":
            self.in_title = True
        if self.skip:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.flush(tag)
        elif tag == "li":
            self.flush("li")
        elif tag == "pre":
            self.flush("pre")
            self.pre += 1
        elif tag in BLOCK:
            self.flush()
        elif tag == "br":
            self.cur.append(("\n", self.href))
        elif tag == "a" and a.get("href"):
            self.href = urllib.parse.urljoin(self.base, a["href"])
        elif tag == "img":
            alt = a.get("alt") or ""
            if alt:
                self.cur.append(("[image: %s] " % alt, None))

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if tag == "title":
            self.in_title = False
        if self.skip:
            return
        if tag == "a":
            self.href = None
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6", "li", "pre") or tag in BLOCK:
            if tag == "pre":
                self.pre = max(0, self.pre - 1)
            self.flush()

    def handle_data(self, data):
        if self.in_title:
            self.title += data
            return
        if self.skip:
            return
        if not self.pre:
            data = re.sub(r"\s+", " ", data)
        self.cur.append((data, self.href))


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Linux; MicroOS) MOS-Browser/1.0",
                                               "Accept": "text/html,text/plain;q=0.9,*/*;q=0.5"})
    with urllib.request.urlopen(req, timeout=20) as r:
        ctype = r.headers.get("Content-Type", "")
        data = r.read(3 * 1024 * 1024)
        final = r.geturl()
    charset = "utf-8"
    m = re.search(r"charset=([\w-]+)", ctype)
    if m:
        charset = m.group(1)
    text = data.decode(charset, "replace")
    if "html" not in ctype and not text.lstrip().lower().startswith(("<!doctype", "<html")):
        return final, final, [("pre", [(text[:200000], None)])]
    rd = Reader(final)
    rd.feed(text)
    rd.flush()
    return final, (rd.title.strip() or final), rd.blocks


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.url = ""
        self.title = ""
        self.blocks = []
        self.task = None
        self.hist = []
        self.fwd = []
        self.layout_cache = None
        self.bookmarks = list(self.settings.get("browser.bookmarks", []) or [])

    def open(self, intent=None):
        if intent and intent.get("url"):
            self.go(intent["url"])

    def go(self, url, push=True):
        url = url.strip()
        if not url:
            return
        if " " in url or "." not in url:
            url = "https://duckduckgo.com/html/?q=" + urllib.parse.quote(url)
        elif "://" not in url:
            url = "https://" + url
        if push and self.url:
            self.hist.append(self.url)
            self.fwd = []
        self.url = url
        self.task = util.Task(fetch, url)
        self.shell.ui.scroll_reset("br:page")
        self.shell.ui.focus = None

    def back(self):
        if self.hist:
            self.fwd.append(self.url)
            self.go(self.hist.pop(), push=False)
            return True
        return False

    def draw(self, ui, rect):
        t = ui.t
        bar_h = ui.dp(48)
        bar = pygame.Rect(rect.x, rect.y, rect.w, bar_h)
        pygame.draw.rect(ui.surf, t["surface"], bar)
        x = bar.x + ui.dp(4)
        if ui.icon_button("br:back", (x + ui.dp(18), bar.centery), "back", 36):
            self.shell.back()
        x += ui.dp(36)
        if not ui.m.compact and ui.icon_button("br:fwd", (x + ui.dp(18), bar.centery), "forward", 36, enabled=bool(self.fwd)):
            self.hist.append(self.url)
            self.go(self.fwd.pop(), push=False)
        if not ui.m.compact:
            x += ui.dp(36)
        fr = pygame.Rect(x + ui.dp(4), bar.y + ui.dp(6), bar.right - x - ui.dp(92), bar_h - ui.dp(12))
        val = self.url if ui.focus == "br:url" else (self.title or self.url)
        nv, sub = ui.text_field("br:url", fr, getattr(self, "_typing", None) if ui.focus == "br:url" and hasattr(self, "_typing") else val,
                                "Search or type a web address", size=13)
        if ui.focus == "br:url":
            self._typing = nv
        elif hasattr(self, "_typing"):
            del self._typing
        if sub:
            self.go(nv)
        if ui.icon_button("br:reload", (bar.right - ui.dp(66), bar.centery), "refresh", 36, enabled=bool(self.url)):
            self.go(self.url, push=False)
        if ui.icon_button("br:menu", (bar.right - ui.dp(24), bar.centery), "menu", 36):
            self._menu(ui)
        body = pygame.Rect(rect.x, bar.bottom, rect.w, rect.h - bar_h)
        if self.task:
            ui.progress(pygame.Rect(body.x, body.y, body.w, ui.dp(3)), None)
            if self.task.done:
                if self.task.error:
                    self.blocks = [("h2", [("Can't open this page", None)]), ("p", [(self.task.error, None)]),
                                   ("p", [("MOS Browser needs an internet connection. Check Wi-Fi in Settings.", None)])]
                    self.title = "Error"
                else:
                    self.url, self.title, self.blocks = self.task.result
                self.task = None
                self.layout_cache = None
        if not self.url and not self.task:
            self._start_page(ui, body)
            return
        self._render(ui, body)

    def _start_page(self, ui, body):
        t = ui.t
        from ..settings.form import Form
        f = Form(ui, body, "br:start")
        f.custom(ui.dp(60), lambda r: (ui.icon("globe", (r.centerx, r.y + ui.dp(24)), 36, t["accent"]),
                                       ui.label("MOS Browser", r.centerx, r.y + ui.dp(48), 14, t["text"], True, anchor="mt")))
        f.text("A lightweight reader: pages are shown as text with tappable links. JavaScript-heavy sites will not work. "
               "Needs internet.")
        f.section("Bookmarks")
        defaults = [("https://en.wikipedia.org/wiki/Raspberry_Pi", "Wikipedia - Raspberry Pi"), ("https://lite.duckduckgo.com/lite/", "DuckDuckGo Lite"),
                    ("https://text.npr.org/", "NPR text news"), ("https://www.raspberrypi.com/documentation/", "Raspberry Pi docs")]
        for u, name in self.bookmarks + defaults:
            if f.row(name, u, "star"):
                self.go(u)
        f.finish()

    def _layout(self, ui, width):
        key = (id(self.blocks), width, ui.m.scale, ui.m.font_scale)
        if self.layout_cache and self.layout_cache[0] == key:
            return self.layout_cache[1], self.layout_cache[2]
        sizes = {"h1": 20, "h2": 17, "h3": 15, "h4": 14, "h5": 13, "h6": 13, "p": 13, "li": 13, "pre": 11}
        lines = []  # (y, x, text, size, bold, mono, href)
        y = 0
        for kind, runs in self.blocks:
            sz = ui.sp(sizes.get(kind, 13))
            bold = kind.startswith("h")
            mono = kind == "pre"
            lh = ui.text.height(sz, bold, mono) + 2
            indent = ui.dp(14) if kind == "li" else 0
            if kind == "li":
                lines.append((y, 0, "•", sz, False, False, None))
            x = indent
            f = ui.text.font(sz, bold, mono)
            for text, href in runs:
                for piece in re.split(r"(\n)", text):
                    if piece == "\n":
                        y += lh
                        x = indent
                        continue
                    words = piece.split(" ") if not mono else [piece]
                    for wi, w in enumerate(words):
                        token = (w + " ") if wi < len(words) - 1 else w
                        if not token:
                            continue
                        tw = f.size(token)[0]
                        if x + tw > width and x > indent:
                            y += lh
                            x = indent
                        lines.append((y, x, token, sz, bold, mono, href))
                        x += tw
            y += lh + ui.dp(8 if bold else 6)
        self.layout_cache = (key, lines, y)
        return lines, y

    def _render(self, ui, body):
        t = ui.t
        pad = ui.dp(12)
        lines, total = self._layout(ui, body.w - 2 * pad)
        off = ui.scroll_begin("br:page", body, total + 2 * pad)
        top = body.y + pad - off
        for (y, x, text, sz, bold, mono, href) in lines:
            yy = top + y
            if yy < body.y - 40 or yy > body.bottom:
                continue
            col = t["accent"] if href else t["text"]
            img = ui.text.render(text, sz, col, bold, mono)
            r = ui.surf.blit(img, (body.x + pad + x, yy))
            if href:
                rid = "br:l:%d:%d" % (y, x)
                ui.region(rid, r, focusable=True)
                pygame.draw.line(ui.surf, col, (r.x, r.bottom - 1), (r.right, r.bottom - 1))
                if ui.clicked(rid):
                    self.go(href)
                elif ui.long_pressed(rid):
                    self.shell.menu((ui.px, ui.py), [("Open", "chevron", lambda h=href: self.go(h)),
                                                     ("Copy link", "copy", lambda h=href: __import__("microos.core.clipboard", fromlist=["x"]).copy(h)),
                                                     ("Download", "download", lambda h=href: self.shell.launch("downloads", {"url": h}))], href[:40])
        ui.scroll_end("br:page", total + 2 * pad)

    def _menu(self, ui):
        def add_bm():
            if self.url and self.url not in [b[0] for b in self.bookmarks]:
                self.bookmarks.append((self.url, self.title or self.url))
                self.settings.set("browser.bookmarks", self.bookmarks)
                self.toast("Bookmarked")
        self.shell.menu((ui.px, ui.py), [("Home", "home", lambda: (setattr(self, "url", ""), setattr(self, "blocks", []))),
                                         ("Bookmark this page", "star", add_bm),
                                         ("Copy link", "copy", lambda: __import__("microos.core.clipboard", fromlist=["x"]).copy(self.url)),
                                         ("Download this page", "download", lambda: self.shell.launch("downloads", {"url": self.url}))])
