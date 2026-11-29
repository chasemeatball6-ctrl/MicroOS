"""MOS Music - music player.

* Library from Music, Downloads and USB drives; titles/artists/albums/durations
  read with ffprobe in the background and cached
* Songs / Albums / Artists / Queue tabs, search
* Now Playing: cover, seek bar (tap or drag), volume, shuffle, repeat (off/all/one)
* Keeps playing in the background with a "Now playing" notification
* Keyboard: Space play/pause, Shift+Left/Right seek 10 s, Shift+Up/Down or +/- volume, N/P next/previous,
  S shuffle, R repeat, Q queue, / search, media keys (play/pause, next, previous, stop)
* Mouse: click/drag the seek bar, wheel over the player = volume, double-click a song
  to play, right-click a song for Play next / Add to queue / Show in Files / Info
"""
import hashlib
import json
import os
import random
import time

import pygame

from ..core import paths, util
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Alert
from ..themes.palette import mix

EXT = (".mp3", ".ogg", ".wav", ".flac", ".opus", ".m4a")
CACHE = lambda: os.path.join(paths.CACHE_DIR, "music-library.json")


def probe(path):
    rc, out, _ = util.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags=title,artist,album:stream_tags=title,artist,album",
                           "-of", "json", path], timeout=10)
    title = os.path.splitext(os.path.basename(path))[0]
    meta = {"title": title, "artist": "Unknown artist", "album": os.path.basename(os.path.dirname(path)) or "Unknown album",
            "duration": 0.0}
    try:
        fmt = json.loads(out).get("format", {})
        d = json.loads(out)
        tags = {}
        for st in d.get("streams") or []:          # OGG/Opus keep their tags on the audio stream
            tags.update({k.lower(): v for k, v in (st.get("tags") or {}).items()})
        tags.update({k.lower(): v for k, v in (fmt.get("tags") or {}).items()})
        meta["duration"] = float(fmt.get("duration") or 0)
        meta["title"] = tags.get("title") or title
        meta["artist"] = tags.get("artist") or meta["artist"]
        meta["album"] = tags.get("album") or meta["album"]
    except (ValueError, AttributeError):
        pass
    return meta


def scan_library():
    roots = [paths.USER_DIRS["Music"], paths.USER_DIRS["Downloads"]]
    if os.path.isdir(paths.MEDIA_DIR):
        roots += [os.path.join(paths.MEDIA_DIR, d) for d in os.listdir(paths.MEDIA_DIR)]
    try:
        with open(CACHE()) as f:
            cache = json.load(f)
    except (OSError, ValueError):
        cache = {}
    lib = {}
    for root in roots:
        for dp, dirs, files in os.walk(root, onerror=lambda e: None):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for fn in sorted(files):
                if not fn.lower().endswith(EXT):
                    continue
                p = os.path.join(dp, fn)
                try:
                    key = "%s|%d|%d" % (p, os.path.getmtime(p), os.path.getsize(p))
                except OSError:
                    continue
                meta = cache.get(key) or probe(p)
                cache[key] = meta
                lib[p] = dict(meta, path=p)
    try:
        os.makedirs(paths.CACHE_DIR, exist_ok=True)
        with open(CACHE(), "w") as f:
            json.dump({k: v for k, v in cache.items() if k.split("|")[0] in lib}, f)
    except OSError:
        pass
    return sorted(lib.values(), key=lambda t: (t["artist"].lower(), t["album"].lower(), t["title"].lower()))


def fmt_time(s):
    s = max(0, int(s))
    return "%d:%02d" % (s // 60, s % 60) if s < 3600 else "%d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60)


def cover(ui, key, size):
    """Generated album cover (gradient + note) - no image files needed."""
    h = int(hashlib.md5(key.encode()).hexdigest()[:6], 16)
    c1 = ((h >> 16) & 255, (h >> 8) & 255, h & 255)
    c1 = tuple(int(60 + v * 0.6) for v in c1)
    c2 = mix(c1, ui.t["accent2"], 0.6)
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    for y in range(0, size, 2):
        pygame.draw.rect(s, mix(c1, c2, y / float(size)), (0, y, size, 2))
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, size, size), border_radius=max(4, size // 8))
    s.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    g = ui.icons.glyph("music", int(size * 0.45), (255, 255, 255), 1.8)
    s.blit(g, g.get_rect(center=(size // 2, size // 2)))
    return s


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.lib = []
        self.scan = util.Task(scan_library)
        self.tab = "songs"
        self.q = ""
        self.group = None          # (kind, name) when an album/artist is open
        self.queue = []            # list of paths
        self.qi = -1
        self.playing = False
        self.paused = False
        self.offset = 0.0
        self.shuffle = False
        self.repeat = "off"        # off | all | one
        self.volume = float(self.settings.get("music.volume", 0.8))
        self.mixer_ok = None
        self.error = None
        self.expanded = False      # portrait: full-screen Now Playing
        self.covers = {}
        self.pending_open = None

    # ------------------------------------------------------------------ audio
    def _mixer(self):
        if self.mixer_ok is None:
            try:
                if not pygame.mixer.get_init():
                    pygame.mixer.init(44100, -16, 2, 2048)
                self.mixer_ok = True
            except pygame.error as e:
                self.mixer_ok = False
                self.error = "No audio output found (%s). Connect HDMI audio, a USB audio adapter or an I2S DAC." % e
        return self.mixer_ok

    @property
    def current(self):
        if 0 <= self.qi < len(self.queue):
            return self.by_path().get(self.queue[self.qi])
        return None

    def by_path(self):
        if getattr(self, "_bp_n", None) != len(self.lib):
            self._bp = {t["path"]: t for t in self.lib}
            self._bp_n = len(self.lib)
        return self._bp

    def play_list(self, tracks, start=0):
        self.queue = [t["path"] for t in tracks]
        if self.shuffle and self.queue:
            first = self.queue.pop(start)
            random.shuffle(self.queue)
            self.queue.insert(0, first)
            start = 0
        self.play_index(start)

    def play_index(self, i, at=0.0):
        if not self.queue or not self._mixer():
            return
        self.qi = i % len(self.queue)
        path = self.queue[self.qi]
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(self.volume)
            pygame.mixer.music.play(start=at) if at else pygame.mixer.music.play()
            self.playing, self.paused, self.offset, self.error = True, False, at, None
        except pygame.error as e:
            self.error = "Can't play %s: %s" % (os.path.basename(path), e)
            self.playing = False
        self._notify()

    def position(self):
        if not (self.playing and self.mixer_ok):
            return self.offset if self.paused else 0.0
        p = pygame.mixer.music.get_pos()
        return self.offset + max(0, p) / 1000.0

    def toggle(self):
        if not self.playing:
            if self.queue:
                self.play_index(max(0, self.qi))
            elif self.lib:
                self.play_list(self.visible_songs(), 0)
            return
        if self.paused:
            pygame.mixer.music.unpause()
            self.paused = False
        else:
            pygame.mixer.music.pause()
            self.paused = True
        self._notify()

    def stop(self):
        if self.mixer_ok:
            pygame.mixer.music.stop()
        self.playing = self.paused = False
        self.shell.notifications.remove(key="music:now")

    def next(self, d=1, auto=False):
        if not self.queue:
            return
        if auto and self.repeat == "one":
            return self.play_index(self.qi)
        n = self.qi + d
        if n >= len(self.queue) or n < 0:
            if self.repeat == "all" or not auto:
                n %= len(self.queue)
            else:
                self.stop()
                return
        self.play_index(n)

    def prev(self):
        if self.position() > 3:
            self.seek(0)
        else:
            self.next(-1)

    def seek(self, sec):
        t = self.current
        if not t or not self.playing:
            return
        sec = max(0.0, min(sec, (t["duration"] or sec + 1) - 0.5))
        try:
            pygame.mixer.music.play(start=sec)
            if self.paused:
                pygame.mixer.music.pause()
            self.offset = sec
        except pygame.error:
            self.toast("Seeking isn't supported for this file type")

    def set_volume(self, v):
        self.volume = min(1.0, max(0.0, v))
        if self.mixer_ok:
            pygame.mixer.music.set_volume(self.volume)
        self.settings.set("music.volume", round(self.volume, 2), defer=True)

    def cycle_repeat(self):
        self.repeat = {"off": "all", "all": "one", "one": "off"}[self.repeat]
        self.toast("Repeat: %s" % {"off": "off", "all": "all songs", "one": "this song"}[self.repeat])

    def toggle_shuffle(self):
        self.shuffle = not self.shuffle
        self.toast("Shuffle on" if self.shuffle else "Shuffle off")

    def _notify(self):
        t = self.current
        if t and self.playing:
            self.shell.notifications.post("music", ("Paused: " if self.paused else "Now playing: ") + t["title"],
                                          "%s · %s" % (t["artist"], t["album"]), 0, key="music:now", persistent=True,
                                          action=lambda: self.shell.launch("music"))

    # ------------------------------------------------------------------ lifecycle
    def open(self, intent=None):
        if intent and intent.get("open"):
            self.pending_open = intent["open"]

    def close(self):
        self.stop()
        if self.mixer_ok:
            pygame.mixer.quit()

    def back(self):
        if self.expanded:
            self.expanded = False
            return True
        if self.group:
            self.group = None
            return True
        return False

    def media_key(self, key):
        {"playpause": self.toggle, "play": self.toggle, "pause": self.toggle, "nextsong": self.next,
         "previoussong": self.prev, "stopcd": self.stop}.get(key, lambda: None)()

    # ------------------------------------------------------------------ data views
    def visible_songs(self):
        songs = self.lib
        if self.group:
            kind, name = self.group
            songs = [t for t in songs if t[kind] == name]
        if self.q:
            q = self.q.lower()
            songs = [t for t in songs if q in t["title"].lower() or q in t["artist"].lower() or q in t["album"].lower()]
        return songs

    def groups(self, kind):
        out = {}
        for t in self.lib:
            out.setdefault(t[kind], []).append(t)
        return sorted(out.items(), key=lambda kv: kv[0].lower())

    # ------------------------------------------------------------------ drawing
    def draw(self, ui, rect):
        t = ui.t
        if self.scan and self.scan.done:
            self.lib = self.scan.result or []
            self.scan = None
            if self.pending_open:
                tracks = [x for x in self.lib if x["path"] == self.pending_open] or [probe(self.pending_open) | {"path": self.pending_open}]
                if tracks[0] not in self.lib:
                    self.lib.append(tracks[0])
                self.play_list(tracks, 0)
                self.pending_open = None
        if self.playing and not self.paused and self.mixer_ok and not pygame.mixer.music.get_busy():
            self.next(auto=True)
        self._keys(ui)
        portrait = rect.h > rect.w
        if portrait and self.expanded:
            return self.draw_now_playing(ui, rect, full=True)
        content, act = self.header(ui, rect, "Music", [("search", "search"), ("refresh", "refresh")])
        if act == "refresh":
            self.scan = util.Task(scan_library)
        elif act == "search":
            ui.focus = "music:q"
        if portrait:
            mini_h = ui.dp(72) if self.current else 0
            lib = pygame.Rect(content.x, content.y, content.w, content.h - mini_h)
            self.draw_library(ui, lib)
            if mini_h:
                self.draw_mini(ui, pygame.Rect(content.x, lib.bottom, content.w, mini_h))
        else:
            pw = int(min(content.w * 0.42, ui.dp(420)))
            lib = pygame.Rect(content.x, content.y, content.w - pw, content.h)
            self.draw_library(ui, lib)
            pr = pygame.Rect(lib.right, content.y, pw, content.h)
            pygame.draw.rect(ui.surf, t["surface"], pr)
            self.draw_now_playing(ui, pr, full=False)
        if self.playing and not self.paused:
            ui.request_tick(ui.now + 0.5)

    def _keys(self, ui):
        if ui.focus:
            return
        rest = []
        for k in ui.keys:
            key = k.key
            if key == "space" or key in ("playpause", "play", "pause"):
                self.toggle()
            elif key == "right" and "shift" in k.mods:
                self.seek(self.position() + 10)
            elif key == "left" and "shift" in k.mods:
                self.seek(self.position() - 10)
            elif (key == "up" and "shift" in k.mods) or key in ("equal", "kpplus"):
                self.set_volume(self.volume + 0.05)
                self.shell.shade.show_hud("volume", int(self.volume * 100))
            elif (key == "down" and "shift" in k.mods) or key in ("minus", "kpminus"):
                self.set_volume(self.volume - 0.05)
                self.shell.shade.show_hud("volume", int(self.volume * 100))
            elif key in ("n", "nextsong"):
                self.next()
            elif key in ("p", "previoussong"):
                self.prev()
            elif key == "s":
                self.toggle_shuffle()
            elif key == "r":
                self.cycle_repeat()
            elif key == "q":
                self.tab = "queue"
            elif key == "slash":
                ui.focus = "music:q"
            elif key == "stopcd":
                self.stop()
            else:
                rest.append(k)
        ui.keys = rest

    def draw_library(self, ui, r):
        t = ui.t
        pad = ui.dp(8)
        self.q, _ = ui.text_field("music:q", (r.x + pad, r.y, r.w - 2 * pad, ui.dp(38)), self.q, "Search songs, artists, albums")
        tabs = [("songs", "Songs"), ("albums", "Albums"), ("artists", "Artists"), ("queue", "Queue")]
        tab = ui.segmented("music:tab", (r.x + pad, r.y + ui.dp(44), r.w - 2 * pad, ui.dp(34)), tabs, self.tab)
        if tab != self.tab:
            self.tab = tab
            self.group = None
        body = pygame.Rect(r.x, r.y + ui.dp(84), r.w, r.h - ui.dp(84))
        if self.scan:
            ui.spinner(body.center)
            ui.label("Reading your music…", body.centerx, body.centery + ui.dp(30), 12, t["text2"], anchor="c")
            return
        if not self.lib:
            ui.empty(body, "music", "No music yet", "Copy MP3, FLAC, OGG or WAV files into the Music folder (USB drive or "
                                                      "File Sharing from your PC), or plug in a USB drive.")
            return
        if self.tab in ("albums", "artists") and not self.group:
            return self.draw_groups(ui, body, "album" if self.tab == "albums" else "artist")
        if self.tab == "queue":
            songs = [self.by_path()[p] for p in self.queue if p in self.by_path()]
            if not songs:
                ui.empty(body, "list", "Queue is empty", "Play a song, or right-click / long-press songs to add them.")
                return
        else:
            songs = self.visible_songs()
        y0 = body.y
        if self.group:
            hr = pygame.Rect(body.x + pad, body.y, body.w - 2 * pad, ui.dp(64))
            img = self._cover(ui, self.group[1], ui.dp(52))
            ui.surf.blit(img, (hr.x, hr.y + ui.dp(6)))
            ui.label(self.group[1], hr.x + ui.dp(62), hr.y + ui.dp(12), 16, t["text"], True, maxw=hr.w - ui.dp(170))
            ui.label("%d songs · %s" % (len(songs), fmt_time(sum(s["duration"] for s in songs))), hr.x + ui.dp(62),
                     hr.y + ui.dp(36), 12, t["text2"])
            if ui.button("music:playgroup", (hr.right - ui.dp(100), hr.y + ui.dp(14), ui.dp(100), ui.dp(36)), "Play", icon="play"):
                self.play_list(songs, 0)
            body = pygame.Rect(body.x, body.y + ui.dp(70), body.w, body.h - ui.dp(70))
        rh = ui.dp(54)
        off = ui.scroll_begin("music:list", body, len(songs) * rh)
        cur = self.current
        first = max(0, off // rh)
        for i in range(first, min(len(songs), first + body.h // rh + 2)):
            s = songs[i]
            rr = pygame.Rect(body.x + pad, body.y + i * rh - off, body.w - 2 * pad, rh)
            rid = "music:s:%d:%s" % (i, self.tab)
            ui.region(rid, rr, focusable=True)
            is_cur = cur is not None and s["path"] == cur["path"]
            if is_cur or ui.is_pressed(rid) or ui.is_hot(rid):
                pygame.draw.rect(ui.surf, t["accent_soft"] if is_cur else t["surface2"], rr, border_radius=ui.dp(10))
            ui.surf.blit(self._cover(ui, s["album"], ui.dp(40)), (rr.x + ui.dp(6), rr.centery - ui.dp(20)))
            x = rr.x + ui.dp(56)
            ui.label(s["title"], x, rr.centery - ui.dp(1), 14, t["accent"] if is_cur else t["text"], is_cur, anchor="bl",
                     maxw=rr.right - x - ui.dp(70))
            ui.label("%s · %s" % (s["artist"], s["album"]), x, rr.centery + ui.dp(2), 11, t["text2"], anchor="tl",
                     maxw=rr.right - x - ui.dp(70))
            ui.label(fmt_time(s["duration"]) if s["duration"] else "", rr.right - ui.dp(10), rr.centery, 12, t["text3"], anchor="mr")
            if ui.clicked(rid) or ui.double_clicked(rid):
                if self.tab == "queue":
                    self.play_index(self.queue.index(s["path"]))
                else:
                    self.play_list(songs, i)
            elif ui.long_pressed(rid):
                self._song_menu(ui, s)
        ui.scroll_end("music:list", len(songs) * rh)

    def draw_groups(self, ui, body, kind):
        t = ui.t
        groups = self.groups(kind)
        if self.q:
            groups = [g for g in groups if self.q.lower() in g[0].lower()]
        cols = max(2, int(body.w // ui.dp(150)))
        cw = body.w / float(cols)
        ch = cw + ui.dp(40)
        rows = (len(groups) + cols - 1) // cols
        off = ui.scroll_begin("music:groups", body, int(rows * ch))
        for i, (name, songs) in enumerate(groups):
            c = pygame.Rect(int(body.x + (i % cols) * cw), int(body.y + (i // cols) * ch) - off, int(cw), int(ch))
            if c.bottom < body.y or c.y > body.bottom:
                continue
            rid = "music:g:%s" % name
            ui.region(rid, c, focusable=True)
            size = int(cw - ui.dp(20))
            ui.surf.blit(self._cover(ui, name, size), (c.x + ui.dp(10), c.y + ui.dp(6)))
            ui.label(name, c.x + ui.dp(10), c.y + size + ui.dp(10), 13, t["text"], True, maxw=size)
            ui.label("%d songs" % len(songs), c.x + ui.dp(10), c.y + size + ui.dp(28), 11, t["text2"])
            if ui.clicked(rid):
                self.group = (kind, name)
                ui.scroll_reset("music:list")
        ui.scroll_end("music:groups", int(rows * ch))

    def _cover(self, ui, key, size):
        k = (key, size)
        if k not in self.covers:
            if len(self.covers) > 80:
                self.covers.clear()
            self.covers[k] = cover(ui, key, size)
        return self.covers[k]

    def _song_menu(self, ui, s):
        def play_next():
            self.queue.insert(self.qi + 1 if self.qi >= 0 else 0, s["path"])
            self.toast("Plays next")

        def add_q():
            self.queue.append(s["path"])
            self.toast("Added to queue")

        def info():
            self.shell.dialog(Alert(s["title"], "Artist: %s\nAlbum: %s\nLength: %s\nFile: %s" % (
                s["artist"], s["album"], fmt_time(s["duration"]), s["path"])))
        self.shell.menu((ui.px, ui.py), [("Play", "play", lambda: self.play_list([s], 0)), ("Play next", "next", play_next),
                                         ("Add to queue", "plus", add_q),
                                         ("Show in Files", "folder", lambda: self.shell.launch("files", {"path": os.path.dirname(s["path"])})),
                                         ("Song info", "info", info)], s["title"])

    def draw_mini(self, ui, r):
        t = ui.t
        cur = self.current
        pygame.draw.rect(ui.surf, t["surface2"], r)
        ui.region("music:mini", r)
        if ui.clicked("music:mini"):
            self.expanded = True
        dur = cur["duration"] or 0
        if dur:
            pygame.draw.rect(ui.surf, t["accent"], (r.x, r.y, int(r.w * min(1, self.position() / dur)), ui.dp(3)))
        ui.surf.blit(self._cover(ui, cur["album"], ui.dp(48)), (r.x + ui.dp(10), r.centery - ui.dp(24)))
        x = r.x + ui.dp(68)
        ui.label(cur["title"], x, r.centery - ui.dp(1), 14, t["text"], True, anchor="bl", maxw=r.right - x - ui.dp(110))
        ui.label(cur["artist"], x, r.centery + ui.dp(2), 11, t["text2"], anchor="tl", maxw=r.right - x - ui.dp(110))
        playing = self.playing and not self.paused
        if ui.icon_button("music:mplay", (r.right - ui.dp(72), r.centery), "pause" if playing else "play", 44, (255, 255, 255), t["accent"]):
            self.toggle()
        if ui.icon_button("music:mnext", (r.right - ui.dp(26), r.centery), "next", 40):
            self.next()

    def draw_now_playing(self, ui, r, full):
        t = ui.t
        if full:
            pygame.draw.rect(ui.surf, t["bg"], r)
            if ui.icon_button("music:collapse", (r.x + ui.dp(26), r.y + ui.dp(26)), "down", 40):
                self.expanded = False
            r = pygame.Rect(r.x, r.y + ui.dp(40), r.w, r.h - ui.dp(40))
        cur = self.current
        pad = ui.dp(20)
        if self.error:
            ui.paragraph(self.error, pygame.Rect(r.x + pad, r.y + ui.dp(8), r.w - 2 * pad, ui.dp(60)), 11, t["danger"])
        # Layout adapts to the panel: the cover shrinks (or is left out on short screens), narrow
        # panels show only prev/play/next, and buttons never get larger than their slot.
        controls_h = ui.dp(230)
        size = int(min(r.w - 2 * pad, r.h - controls_h - ui.dp(30)))
        if size >= ui.dp(56):
            cr = pygame.Rect(0, 0, size, size)
            cr.midtop = (r.centerx, r.y + ui.dp(24))
            if cur:
                ui.surf.blit(self._cover(ui, cur["album"], size), cr)
            else:
                pygame.draw.rect(ui.surf, t["surface2"], cr, border_radius=size // 8)
                ui.icon("music", cr.center, size / ui.m.scale * 0.35, t["text3"], 1.6)
            y = cr.bottom + ui.dp(16)
        else:
            y = r.y + ui.dp(10)
        ui.label(cur["title"] if cur else "Not playing", r.centerx, y, 18, t["text"], True, anchor="mt", maxw=r.w - 2 * pad)
        ui.label("%s · %s" % (cur["artist"], cur["album"]) if cur else "Pick a song to start", r.centerx, y + ui.dp(28), 12,
                 t["text2"], anchor="mt", maxw=r.w - 2 * pad)
        y += ui.dp(56)
        # seek bar (tap / drag / click)
        dur = (cur or {}).get("duration") or 0
        pos = self.position()
        sr = pygame.Rect(r.x + pad - ui.dp(10), y, r.w - 2 * pad + ui.dp(20), ui.dp(30))
        v = ui.slider("music:seek", sr, (pos / dur) if dur else 0, enabled=bool(cur and dur))
        if ui.active == "music:seek" and ui.released and dur:
            self.seek(v * dur)
        ui.label(fmt_time(v * dur if ui.active == "music:seek" and ui.down else pos), r.x + pad, y + ui.dp(30), 11, t["text3"])
        ui.label(fmt_time(dur), r.right - pad, y + ui.dp(30), 11, t["text3"], anchor="tr")
        y += ui.dp(66)
        avail = r.w - 2 * pad
        five = avail >= 5 * ui.dp(46)                   # room for shuffle and repeat too?
        g = min(ui.dp(62), avail // (5 if five else 3))
        slot = g / float(ui.m.scale)                    # slot width in dp: buttons never exceed it
        cx = r.centerx
        playing = self.playing and not self.paused
        if five and ui.icon_button("music:shuf", (cx - 2 * g, y), "shuffle", min(38, slot), t["accent"] if self.shuffle else t["text2"]):
            self.toggle_shuffle()
        if ui.icon_button("music:prev", (cx - g, y), "prev", min(44, slot)):
            self.prev()
        if ui.icon_button("music:play", (cx, y), "pause" if playing else "play", min(58, slot), (255, 255, 255), t["accent"]):
            self.toggle()
        if ui.icon_button("music:next", (cx + g, y), "next", min(44, slot)):
            self.next()
        if five and ui.icon_button("music:rep", (cx + 2 * g, y), "repeat", min(38, slot), t["accent"] if self.repeat != "off" else t["text2"]):
            self.cycle_repeat()
        if five and self.repeat == "one":
            ui.label("1", cx + 2 * g + ui.dp(10), y + ui.dp(8), 9, t["accent"], True)
        y += ui.dp(42)
        if y + ui.dp(30) <= r.bottom:                    # volume slider only if it fits (wheel / keys always work)
            vv = ui.slider("music:vol", pygame.Rect(r.x + pad - ui.dp(10), y, r.w - 2 * pad + ui.dp(20), ui.dp(30)),
                           self.volume, icon="volume")
            if ui.active == "music:vol" and (ui.down or ui.released):
                self.set_volume(vv)
        # mouse wheel anywhere over the player changes the volume
        if ui.wheel_y and r.collidepoint(ui.px, ui.py):
            self.set_volume(self.volume + 0.05 * (1 if ui.wheel_y > 0 else -1))
            self.shell.shade.show_hud("volume", int(self.volume * 100))
