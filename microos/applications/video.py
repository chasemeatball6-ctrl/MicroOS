"""MOS Video: video library and player.

Video is decoded by ffmpeg in a separate process, scaled to the screen
size there, and streamed into MicroOS as RGB frames; audio goes straight
to ALSA from the same ffmpeg process.  On the Pi Zero 2 W expect smooth
playback for SD-resolution files (480p and below); 720p+ H.264 is software
decoded and may drop frames (documented limitation).
"""
import os
import subprocess
import threading
import time

import pygame

from ..core import paths, util, log
from ..launcher.appbase import App as BaseApp

L = log.get("video")
EXT = (".mp4", ".mkv", ".avi", ".webm", ".mov", ".m4v", ".mpg", ".mpeg")


def probe(path):
    rc, out, _ = util.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=width,height:format=duration", "-of", "default=nw=1", path], timeout=10)
    d = {}
    for ln in out.splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            d[k] = v
    try:
        return int(d.get("width", 0)), int(d.get("height", 0)), float(d.get("duration", 0) or 0)
    except ValueError:
        return 0, 0, 0.0


class Player:
    def __init__(self, path, box, start=0.0, audio=True):
        self.path = path
        w, h, self.duration = probe(path)
        if not w:
            w, h = 640, 360
        s = min(box[0] / float(w), box[1] / float(h))
        self.w, self.h = max(2, int(w * s) // 2 * 2), max(2, int(h * s) // 2 * 2)
        self.start = start
        self.t0 = time.monotonic()
        self.frame = None
        self.running = True
        self.error = None
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-re"]
        if start:
            cmd += ["-ss", "%.2f" % start]
        cmd += ["-i", path, "-map", "0:v:0", "-vf", "scale=%d:%d" % (self.w, self.h), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        if audio:
            cmd += ["-map", "0:a:0?", "-f", "alsa", "default"]
        try:
            self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        except FileNotFoundError:
            self.proc = None
            self.error = "ffmpeg is not installed"
            self.running = False
            return
        threading.Thread(target=self._read, daemon=True).start()

    def position(self):
        return self.start + (time.monotonic() - self.t0)

    def _read(self):
        n = self.w * self.h * 3
        while self.running:
            buf = bytearray()
            while len(buf) < n:
                c = self.proc.stdout.read(n - len(buf))
                if not c:
                    break
                buf += c
            if len(buf) < n:
                break
            self.frame = bytes(buf)
            util.wake()
        if self.running and self.proc.wait() not in (0, None):
            err = (self.proc.stderr.read() or b"").decode("utf8", "replace").strip().splitlines()
            # retry without audio if the audio device was the problem
            self.error = err[-1] if err else "playback failed"
        self.running = False
        util.wake()

    def stop(self):
        self.running = False
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()


class App(BaseApp):
    keep_alive = False

    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.files = None
        self.player = None
        self.current = None
        self.paused_at = None
        self.controls_until = 0
        self.audio = True
        self.scan = util.Task(self._scan)
        self.fullscreen = False

    @property
    def keep_screen_on(self):
        return self.player is not None and self.player.running

    def _scan(self):
        out = []
        roots = [paths.USER_DIRS["Videos"], paths.USER_DIRS["Downloads"], paths.CAMERA_DIR]
        if os.path.isdir(paths.MEDIA_DIR):
            roots += [os.path.join(paths.MEDIA_DIR, d) for d in os.listdir(paths.MEDIA_DIR)]
        for root in roots:
            for dp, dirs, files in os.walk(root, onerror=lambda e: None):
                for f in sorted(files):
                    if f.lower().endswith(EXT):
                        p = os.path.join(dp, f)
                        if p not in out:
                            out.append(p)
        return out

    def open(self, intent=None):
        if intent and intent.get("open"):
            self.current = intent["open"]
            self._start(0.0)

    def pause(self):
        self._stop()

    def close(self):
        self._stop()

    def back(self):
        if self.current:
            self._stop()
            self.current = None
            self.fullscreen = False
            return True
        return False

    def _stop(self):
        if self.player:
            self.paused_at = self.player.position()
            self.player.stop()
            self.player = None

    def _start(self, at):
        self._box = None
        self._pending_start = at

    def draw(self, ui, rect):
        t = ui.t
        if self.scan and self.scan.done:
            self.files = self.scan.result or []
            self.scan = None
        if self.current:
            self.fullscreen = True
            self._draw_player(ui, rect)
            return
        self.fullscreen = False
        content, act = self.header(ui, rect, "Video", [("refresh", "refresh")])
        if act == "refresh":
            self.scan = util.Task(self._scan)
        if self.files is None:
            ui.spinner(content.center)
            return
        if not self.files:
            ui.empty(content, "video", "No videos", "Copy videos to the Videos folder, record with Camera, or plug in a USB drive.")
            return
        rh = ui.dp(52)
        off = ui.scroll_begin("video:list", content, len(self.files) * rh)
        for i, p in enumerate(self.files):
            r = pygame.Rect(content.x + ui.dp(4), content.y + i * rh - off, content.w - ui.dp(8), rh)
            if r.bottom < content.y or r.y > content.bottom:
                continue
            try:
                sz = util.human_size(os.path.getsize(p))
            except OSError:
                sz = ""
            if ui.row("video:f:%d" % i, r, os.path.basename(p), "%s · %s" % (os.path.basename(os.path.dirname(p)), sz), "video"):
                self.current = p
                self._start(0.0)
        ui.scroll_end("video:list", len(self.files) * rh)

    def _draw_player(self, ui, rect):
        t = ui.t
        ui.surf.fill((0, 0, 0), rect)
        if getattr(self, "_pending_start", None) is not None:
            at = self._pending_start
            self._pending_start = None
            self.player = Player(self.current, rect.size, at, self.audio)
            self.paused_at = None
            self.controls_until = ui.now + 3
        p = self.player
        if p and p.error and "alsa" in p.error.lower() and self.audio:
            # no audio device: play silently instead of failing
            self.audio = False
            self._start(p.position())
            p.stop()
            self.player = None
            return
        if p and p.frame:
            img = pygame.image.frombuffer(p.frame, (p.w, p.h), "RGB")
            ui.surf.blit(img, img.get_rect(center=rect.center))
        elif p and p.error:
            ui.empty(rect, "warning", "Cannot play this video", p.error)
        elif p and p.running:
            ui.spinner(rect.center)
        ui.region("video:surface", rect, drag=True)
        if ui.clicked("video:surface"):
            self.controls_until = ui.now + 3 if self.controls_until < ui.now else 0
        if ui.double_clicked("video:surface"):
            self._seek(10 if ui.px > rect.centerx else -10)
        for k in ui.keys:
            if k.key == "space":
                self._toggle()
            elif k.key in ("left", "right"):
                self._seek(10 if k.key == "right" else -10)
        dur = p.duration if p else 0
        if ui.now < self.controls_until or not p or not p.running:
            bar = pygame.Rect(rect.x, rect.bottom - ui.dp(64), rect.w, ui.dp(64))
            ui.rect(bar, (0, 0, 0, 150))
            top = pygame.Rect(rect.x, rect.y, rect.w, ui.dp(44))
            ui.rect(top, (0, 0, 0, 150))
            if ui.icon_button("video:back", (top.x + ui.dp(22), top.centery), "back", 38, (255, 255, 255)):
                self.back()
                return
            ui.label(os.path.basename(self.current), top.x + ui.dp(46), top.centery, 12, (240, 240, 245), anchor="ml",
                     maxw=top.w - ui.dp(60))
            pos = p.position() if p and p.running else (self.paused_at or 0)
            playing = bool(p and p.running)
            if ui.icon_button("video:play", (bar.x + ui.dp(28), bar.centery), "pause" if playing else "play", 44, (255, 255, 255)):
                self._toggle()
            sr = pygame.Rect(bar.x + ui.dp(60), bar.centery - ui.dp(14), bar.w - ui.dp(150), ui.dp(28))
            if dur:
                v = ui.slider("video:seek", sr, pos / dur)
                if ui.active == "video:seek" and ui.released:
                    self._seek_to(v * dur)
            ui.label("%s / %s" % (util.human_time(pos), util.human_time(dur)), bar.right - ui.dp(10), bar.centery, 10,
                     (220, 220, 230), anchor="mr")
            ui.request_tick(ui.now + 0.5)

    def _toggle(self):
        if self.player and self.player.running:
            self._stop()
        else:
            self._start(self.paused_at or 0.0)
        self.controls_until = time.monotonic() + 3

    def _seek(self, d):
        pos = self.player.position() if self.player else (self.paused_at or 0)
        self._seek_to(max(0.0, pos + d))

    def _seek_to(self, pos):
        self._stop()
        self._start(pos)
