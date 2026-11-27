"""MOS Screenshot: take screenshots (now or after a delay) and record the
screen to a video file.  Recording captures MicroOS's own frames at 5 fps
and encodes them with ffmpeg (MJPEG in AVI: light enough for the Zero 2 W)."""
import os
import subprocess
import time

import pygame

from ..core import paths, util
from ..launcher.appbase import App as BaseApp
from ..settings.form import Form


class Recorder:
    def __init__(self, shell, fps=5):
        self.shell = shell
        self.fps = fps
        self.last = 0
        self.size = shell.canvas.get_size()
        os.makedirs(paths.USER_DIRS["Videos"], exist_ok=True)
        self.path = os.path.join(paths.USER_DIRS["Videos"], time.strftime("Screen_%Y%m%d_%H%M%S.avi"))
        self.started = time.monotonic()
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", "%dx%d" % self.size, "-r", str(fps), "-i", "-", "-c:v", "mjpeg", "-q:v", "5", self.path]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def __call__(self, canvas):
        now = time.monotonic()
        if now - self.last < 1.0 / self.fps:
            self.shell.ui.request_tick(self.last + 1.0 / self.fps)
            return
        if canvas.get_size() != self.size:
            self.stop()
            self.shell.toast("Recording stopped: screen size changed")
            return
        self.last = now
        try:
            self.proc.stdin.write(pygame.image.tobytes(canvas, "RGB"))
        except (OSError, ValueError):
            self.stop()
        self.shell.ui.request_tick(now + 1.0 / self.fps)

    def stop(self):
        if self in self.shell.frame_hooks:
            self.shell.frame_hooks.remove(self)
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()
        self.shell.notifications.post("screenshot", "Screen recording saved", os.path.basename(self.path),
                                      action=lambda: self.shell.launch("video", {"open": self.path}))


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.delay = 3
        self.pending = None

    def recorder(self):
        for h in self.shell.frame_hooks:
            if isinstance(h, Recorder):
                return h
        return None

    def draw(self, ui, rect):
        t = ui.t
        sh = self.shell
        if self.pending and time.monotonic() >= self.pending:
            self.pending = None
            sh.pending_screenshot = True
        content, _ = self.header(ui, rect, "Screenshot")
        f = Form(ui, content, "ss:form")
        f.section("Screenshot")
        self.delay = f.segmented("Delay", [(0, "None"), (3, "3 s"), (5, "5 s"), (10, "10 s")], self.delay)
        if f.button("Take screenshot" + (" in %d s" % self.delay if self.delay else ""), "filled", icon="screenshot"):
            if self.delay:
                self.pending = time.monotonic() + self.delay
                self.toast("Go to the screen you want - capturing in %d s" % self.delay)
                sh.go_home()
            else:
                sh.go_home()
                sh.pending_screenshot = True
        f.text("Shortcuts: quick-settings Screenshot tile, or the Print Screen key on a USB keyboard. "
               "Screenshots are saved in Pictures/Screenshots.")
        f.section("Screen recording")
        rec = self.recorder()
        if rec:
            f.info("Recording", util.human_time(time.monotonic() - rec.started))
            if f.button("Stop recording", "danger", icon="stop"):
                rec.stop()
            ui.request_tick(ui.now + 1)
        else:
            if f.button("Start recording", "tonal", icon="record", enabled=util.have("ffmpeg")):
                sh.frame_hooks.append(Recorder(sh))
                self.toast("Recording - a red dot shows in the status bar")
            f.text("Records the MicroOS screen at 5 frames per second (no audio) to Videos. Stop it from this app.")
        f.section("Recent screenshots")
        try:
            shots = sorted(os.listdir(paths.SCREENSHOTS), reverse=True)[:8]
        except OSError:
            shots = []
        if not shots:
            f.text("None yet.")
        for s in shots:
            if f.row(s, None, "image"):
                sh.launch("gallery", {"open": os.path.join(paths.SCREENSHOTS, s)})
        f.finish()
        if self.pending:
            ui.request_tick(self.pending)

    @property
    def keep_alive(self):
        return True
