"""MOS Web: the full web browser (Chromium), started in "focus mode".

A Raspberry Pi Zero 2 W has 512 MB of RAM - not enough for Chromium *and* the MicroOS
interface with its apps. So opening a page works like this:

  1. this screen takes the address or search (MicroOS on-screen keyboard works here)
  2. MicroOS closes every app, saves where you were, and exits completely (code 10)
  3. mos-session runs the browser (Chromium in the "cage" kiosk compositor) with the
     whole Pi to itself
  4. closing the browser window brings MicroOS straight back to this screen

Inside the browser: touch and mouse work; typing needs a USB keyboard (Chromium has no
on-screen keyboard on Linux). Without Chromium (simulator, very old images) the text-mode
Lite Browser is offered instead.
"""
import os
import re
import shutil
import time
from urllib.parse import quote_plus

import pygame

from ..core import paths
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm, Choice

SEARCH = {
    "duckduckgo": ("DuckDuckGo", "https://duckduckgo.com/?q=%s"),
    "google": ("Google", "https://www.google.com/search?q=%s"),
    "bing": ("Bing", "https://www.bing.com/search?q=%s"),
}
DEFAULT_SHORTCUTS = [["Google", "https://www.google.com"], ["Wikipedia", "https://www.wikipedia.org"],
                     ["YouTube", "https://www.youtube.com"]]
EXIT_WEB = 10


def browser_path():
    for name in ("chromium", "chromium-browser"):
        p = shutil.which(name)
        if p:
            return p
    return None


def full_browser_available(shell):
    if os.environ.get("MOS_WEB_FAKE") == "1":
        return True
    return bool(browser_path()) and shutil.which("cage") is not None and shell.backend.name in ("fb", "sdl-kmsdrm")


def to_url(text, engine="duckduckgo"):
    t = (text or "").strip()
    if not t:
        return None
    if re.match(r"^[a-z][a-z0-9+.-]*://", t, re.I):
        return t
    if " " not in t and re.match(r"^(localhost|[\w-]+(\.[\w-]+)+|\d+\.\d+\.\d+\.\d+)(:\d+)?(/.*)?$", t):
        return "https://" + t
    return SEARCH.get(engine, SEARCH["duckduckgo"])[1] % quote_plus(t)


def label_for(url):
    m = re.match(r"^[a-z]+://(www\.)?([^/?#]+)", url or "")
    return m.group(2) if m else url


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.text = ""

    def open(self, intent=None):
        if intent and intent.get("url"):
            self.text = intent["url"]

    # ----------------------------------------------------------------- data
    @property
    def engine(self):
        return self.settings.get("web.search", "duckduckgo") or "duckduckgo"

    def shortcuts(self):
        s = self.settings.get("web.shortcuts", None)
        return [list(x) for x in (DEFAULT_SHORTCUTS if s is None else s)]

    def history(self):
        return list(self.settings.get("web.history", []) or [])

    # ----------------------------------------------------------------- go
    def go(self, text):
        url = to_url(text, self.engine)
        if not url:
            self.shell.ui.focus = "web:addr"     # empty: open the keyboard on the address box
            return
        if not full_browser_available(self.shell):
            self.shell.launch("browser", {"url": url})
            return
        hist = [u for u in self.history() if u != url]
        self.settings.set("web.history", ([url] + hist)[:12])
        others = [a for a in self.shell.recent if a != self.info.id]
        if others and self.settings.get("web.confirm_close", True):
            names = ", ".join(self.shell.apps_info[a].name for a in others[:4] if a in self.shell.apps_info)
            self.shell.dialog(Confirm(
                "Open the web?",
                "To give the browser all of the Pi's memory, MicroOS closes everything else while it is open "
                "(%s). MicroOS comes back when you close the browser window." % names,
                "Open", lambda: self.shell.request_web(url)))
        else:
            self.shell.request_web(url)

    # ----------------------------------------------------------------- UI
    def draw(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "Web", [("menu", "menu")])
        if act == "menu":
            self._menu(ui)
        avail = full_browser_available(self.shell)
        maxw = min(content.w - ui.dp(24), ui.dp(720))
        x = content.centerx - maxw // 2
        y = content.y + ui.dp(10)
        # address / search box
        fr = pygame.Rect(x, y, maxw - ui.dp(96), ui.dp(44))
        self.text, submitted = ui.text_field("web:addr", fr, self.text,
                                             "Search %s or type a web address" % SEARCH[self.engine][0],
                                             on_enter=None, size=15)
        if ui.button("web:go", (fr.right + ui.dp(8), y, ui.dp(88), fr.h), "Go", "filled", "search") or submitted:
            ui.focus = None
            self.go(self.text)
        y = fr.bottom + ui.dp(14)
        # shortcuts
        ui.label("SHORTCUTS", x, y, 11, t["accent"], True)
        y += ui.dp(20)
        tile = ui.dp(84)
        cols = max(1, maxw // (tile + ui.dp(8)))
        sc = self.shortcuts()
        for i, (name, url) in enumerate(sc + [["Add", None]]):
            r = pygame.Rect(x + (i % cols) * (tile + ui.dp(8)), y + (i // cols) * (tile + ui.dp(8)), tile, tile)
            rid = "web:sc:%d" % i
            ui.region(rid, r, focusable=True)
            ui.card(r, t["surface3"] if ui.is_pressed(rid) else t["surface2"])
            if url:
                pygame.draw.circle(ui.surf, t["accent"], (r.centerx, r.y + ui.dp(30)), ui.dp(18))
                ui.label((name[:1] or "?").upper(), r.centerx, r.y + ui.dp(30), 16, (255, 255, 255), True, anchor="c")
            else:
                ui.icon("plus", (r.centerx, r.y + ui.dp(30)), 24, t["text2"])
            ui.label(name, r.centerx, r.bottom - ui.dp(10), 11, t["text"], anchor="mb", maxw=r.w - ui.dp(6))
            if ui.clicked(rid):
                if url:
                    self.go(url)
                else:
                    self._add_shortcut()
            elif url and ui.long_pressed(rid):
                self.shell.menu((ui.px, ui.py), [("Open", "globe", lambda u=url: self.go(u)),
                                                 ("Remove", "trash", lambda i=i: self._remove_shortcut(i))], name)
        rows = (len(sc) + 1 + cols - 1) // cols
        y += rows * (tile + ui.dp(8)) + ui.dp(6)
        # recent
        hist = self.history()
        if hist:
            ui.label("RECENT", x, y, 11, t["accent"], True)
            y += ui.dp(20)
            for i, url in enumerate(hist[:5]):
                rr = pygame.Rect(x, y, maxw, ui.dp(36))
                if rr.bottom > content.bottom - ui.dp(90):
                    break
                rid = "web:h:%d" % i
                ui.region(rid, rr, focusable=True)
                if ui.is_pressed(rid) or ui.is_hot(rid):
                    pygame.draw.rect(ui.surf, t["surface2"], rr, border_radius=ui.dp(8))
                ui.icon("clock", (rr.x + ui.dp(16), rr.centery), 16, t["text3"])
                ui.label(label_for(url), rr.x + ui.dp(34), rr.centery, 13, t["text"], anchor="ml", maxw=maxw - ui.dp(40))
                if ui.clicked(rid):
                    self.go(url)
                y += rr.h
        # how it works
        note = pygame.Rect(x, max(y + ui.dp(8), content.bottom - ui.dp(84)), maxw, ui.dp(76))
        if note.y < content.bottom:
            ui.card(note, t["surface"])
            msg = ("Focus mode: while the browser is open, MicroOS closes everything else so the web gets the "
                   "whole Pi. Close the browser window (X, top right) to come back. Touch and mouse work in the "
                   "browser; for typing there, plug in a USB keyboard.") if avail else \
                  ("The full browser is not available here, so pages open in the Lite Browser (text only).")
            ui.paragraph(msg, note.inflate(-ui.dp(20), -ui.dp(14)), 11, t["text2"])

    def _menu(self, ui):
        name = SEARCH[self.engine][0]
        self.shell.menu((ui.px, ui.py), [
            ("Search engine: %s" % name, "search", self._pick_engine),
            ("Clear recent", "trash", lambda: self.settings.set("web.history", [])),
            ("Lite Browser (text only)", "globe_s", lambda: self.shell.launch("browser", {"url": to_url(self.text, self.engine) or ""})),
        ])

    def _pick_engine(self):
        self.shell.dialog(Choice("Search engine", [(k, v[0]) for k, v in SEARCH.items()], self.engine,
                                 lambda k: self.settings.set("web.search", k)))

    def _add_shortcut(self):
        def save(text):
            url = to_url(text, self.engine)
            if url:
                self.settings.set("web.shortcuts", self.shortcuts() + [[label_for(url).split(".")[0].title(), url]])
        self.shell.prompt("Add shortcut", self.text if to_url(self.text) and "://" in (to_url(self.text) or "") else "",
                          save, placeholder="example.com")

    def _remove_shortcut(self, i):
        sc = self.shortcuts()
        if 0 <= i < len(sc):
            sc.pop(i)
            self.settings.set("web.shortcuts", sc)
