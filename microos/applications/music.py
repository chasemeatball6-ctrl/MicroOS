"""MOS Music: plays MP3/OGG/FLAC/WAV from Music, Downloads and USB drives
with pygame.mixer.  Library list + now-playing panel (side by side in
landscape).  Playback continues in the background while the app is kept
alive in recents."""
import os
import random

import pygame

from ..core import paths, util
from ..launcher.appbase import App as BaseApp

EXT = (".mp3", ".ogg", ".wav", ".flac", ".opus", ".m4a")


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.tracks = []
        self.idx = None
        self.playing = False
        self.paused = False
        self.length = None
        self.offset = 0.0
        self.shuffle = False
        self.repeat = False
        self.error = None
        self.scan = util.Task(self._scan)
        self.mixer_ok = None

    def _scan(self):
        out = []
        roots = [paths.USER_DIRS["Music"], paths.USER_DIRS["Downloads"]] + \
            ([os.path.join(paths.MEDIA_DIR, d) for d in os.listdir(paths.MEDIA_DIR)] if os.path.isdir(paths.MEDIA_DIR) else [])
        for root in roots:
            for dp, dirs, files in os.walk(root, onerror=lambda e: None):
                for f in sorted(files):
                    if f.lower().endswith(EXT):
                        out.append(os.path.join(dp, f))
        return out

    def open(self, intent=None):
        if intent and intent.get("open"):
            p = intent["open"]
            if p not in self.tracks:
                self.tracks.insert(0, p)
            self.play(self.tracks.index(p))

    def close(self):
        if self.mixer_ok:
            pygame.mixer.music.stop()
            pygame.mixer.quit()

    def _mixer(self):
        if self.mixer_ok is None:
            try:
                if not pygame.mixer.get_init():
                    pygame.mixer.init(44100, -16, 2, 2048)
                self.mixer_ok = True
            except pygame.error as e:
                self.mixer_ok = False
                self.error = "No audio output: %s" % e
        return self.mixer_ok

    def play(self, i):
        if not self._mixer() or not self.tracks:
            return
        self.idx = i % len(self.tracks)
        path = self.tracks[self.idx]
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(1.0)
            pygame.mixer.music.play()
            self.playing, self.paused, self.offset, self.error = True, False, 0.0, None
            try:
                self.length = pygame.mixer.Sound(path).get_length() if os.path.getsize(path) < 12 * 1024 * 1024 and \
                    path.lower().endswith((".wav", ".ogg")) else None
            except pygame.error:
                self.length = None
        except pygame.error as e:
            self.error = "Cannot play %s: %s" % (os.path.basename(path), e)
            self.playing = False

    def toggle(self):
        if not self.playing:
            self.play(self.idx or 0)
        elif self.paused:
            pygame.mixer.music.unpause()
            self.paused = False
        else:
            pygame.mixer.music.pause()
            self.paused = True

    def next(self, d=1):
        if not self.tracks:
            return
        if self.shuffle:
            self.play(random.randrange(len(self.tracks)))
        else:
            self.play((self.idx or 0) + d)

    def draw(self, ui, rect):
        t = ui.t
        if self.scan and self.scan.done:
            for p in self.scan.result or []:
                if p not in self.tracks:
                    self.tracks.append(p)
            self.scan = None
        if self.playing and not self.paused and self.mixer_ok and not pygame.mixer.music.get_busy():
            if self.repeat and self.idx is not None:
                self.play(self.idx)
            elif self.idx is not None and (self.idx + 1 < len(self.tracks) or self.shuffle):
                self.next()
            else:
                self.playing = False
        content, act = self.header(ui, rect, "Music", [("refresh", "refresh")])
        if act == "refresh":
            self.scan = util.Task(self._scan)
        land = content.w > content.h * 1.15
        if land:
            pw = int(content.w * 0.45)
            lib = pygame.Rect(content.x, content.y, content.w - pw, content.h)
            player = pygame.Rect(lib.right, content.y, pw, content.h)
        else:
            ph = ui.dp(170) if not ui.m.compact else ui.dp(140)
            lib = pygame.Rect(content.x, content.y, content.w, content.h - ph)
            player = pygame.Rect(content.x, lib.bottom, content.w, ph)
        self._library(ui, lib)
        self._player(ui, player, land)
        if self.playing and not self.paused:
            ui.request_tick(ui.now + 1.0)

    def _library(self, ui, r):
        t = ui.t
        if self.scan:
            ui.spinner(r.center)
            return
        if not self.tracks:
            ui.empty(r, "music", "No music found", "Copy MP3, OGG, FLAC or WAV files into the Music folder or plug in a USB drive.")
            return
        rh = ui.dp(48)
        off = ui.scroll_begin("music:lib", r, len(self.tracks) * rh)
        first = max(0, off // rh)
        for i in range(first, min(len(self.tracks), first + r.h // rh + 2)):
            p = self.tracks[i]
            rr = pygame.Rect(r.x + ui.dp(4), r.y + i * rh - off, r.w - ui.dp(8), rh)
            name = os.path.splitext(os.path.basename(p))[0]
            cur = i == self.idx
            if ui.row("music:t:%d" % i, rr, name, os.path.basename(os.path.dirname(p)), "music",
                      icon_color=t["accent"] if cur else t["text3"], trailing="check" if cur else None, value=cur):
                self.play(i)
        ui.scroll_end("music:lib", len(self.tracks) * rh)

    def _player(self, ui, r, land):
        t = ui.t
        pygame.draw.rect(ui.surf, t["surface"], r)
        if self.error:
            ui.paragraph(self.error, pygame.Rect(r.x + ui.dp(12), r.y + ui.dp(8), r.w - ui.dp(24), ui.dp(40)), 11, t["danger"])
        name = os.path.splitext(os.path.basename(self.tracks[self.idx]))[0] if self.idx is not None and self.tracks else "Not playing"
        cy = r.y + (r.h * 0.3 if land else ui.dp(34))
        if land:
            art = pygame.Rect(0, 0, ui.dp(90), ui.dp(90))
            art.center = (r.centerx, int(r.y + r.h * 0.28))
            pygame.draw.rect(ui.surf, t["accent_soft"], art, border_radius=ui.dp(18))
            ui.icon("music", art.center, 44, t["accent"])
            cy = art.bottom + ui.dp(18)
        ui.label(name, r.centerx, int(cy), 15, t["text"], True, anchor="c", maxw=r.w - ui.dp(24))
        pos = (pygame.mixer.music.get_pos() / 1000.0 + self.offset) if (self.mixer_ok and self.playing) else 0.0
        pr = pygame.Rect(r.x + ui.dp(24), int(cy + ui.dp(18)), r.w - ui.dp(48), ui.dp(4))
        ui.progress(pr, (pos / self.length) if self.length else (0 if not self.playing else None) if False else
                    ((pos / self.length) if self.length else 0))
        ui.label(util.human_time(max(0, pos)), pr.x, pr.bottom + ui.dp(4), 10, t["text3"])
        if self.length:
            ui.label(util.human_time(self.length), pr.right, pr.bottom + ui.dp(4), 10, t["text3"], anchor="tr")
        by = int(pr.bottom + ui.dp(36))
        cx = r.centerx
        g = ui.dp(54)
        if ui.icon_button("music:shuf", (cx - 2 * g, by), "shuffle", 36, t["accent"] if self.shuffle else t["text2"]):
            self.shuffle = not self.shuffle
        if ui.icon_button("music:prev", (cx - g, by), "prev", 42):
            self.next(-1)
        playing = self.playing and not self.paused
        if ui.icon_button("music:play", (cx, by), "pause" if playing else "play", 52, (255, 255, 255), t["accent"]):
            self.toggle()
        if ui.icon_button("music:next", (cx + g, by), "next", 42):
            self.next(1)
        if ui.icon_button("music:rep", (cx + 2 * g, by), "repeat", 36, t["accent"] if self.repeat else t["text2"]):
            self.repeat = not self.repeat
        for k in ui.keys:
            if k.key == "space":
                self.toggle()
