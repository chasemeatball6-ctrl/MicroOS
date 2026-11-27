"""MOS QR Scanner: camera preview, frames decoded with zbarimg in the
background about twice a second.  Understands URLs, Wi-Fi QR codes
(offers to join) and plain text (copy)."""
import os
import re
import tempfile
import time

import pygame

from ..camera import capture
from ..core import util, clipboard, paths
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm, Alert


def decode(path):
    rc, out, err = util.run(["zbarimg", "-q", "--raw", path], timeout=6)
    return out.strip() if rc == 0 and out.strip() else None


def parse_wifi(s):
    if not s.startswith("WIFI:"):
        return None
    d = {}
    for m in re.finditer(r"([TSPH]):((?:\\.|[^;])*);", s[5:]):
        d[m.group(1)] = re.sub(r"\\(.)", r"\1", m.group(2))
    return d


class App(BaseApp):
    fullscreen = True
    keep_alive = False
    uses_camera = True

    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.stream = None
        self.task = None
        self.last_try = 0
        self.result = None
        self.msg = None
        self.retry = 0
        self.camera_active = False
        self.tmp = os.path.join(tempfile.gettempdir(), "mos-qr-%d.bmp" % os.getpid())

    def pause(self):
        self._stop()

    def close(self):
        self._stop()
        try:
            os.remove(self.tmp)
        except OSError:
            pass

    def _stop(self):
        if self.stream:
            self.stream.stop()
            self.stream = None
        self.camera_active = False

    def draw(self, ui, rect):
        t = ui.t
        ui.surf.fill((0, 0, 0), rect)
        if not util.have("zbarimg") and not capture.TEST:
            ui.empty(rect, "qr_scan", "QR decoder missing", "Package zbar-tools is not installed.")
        elif self.result is None:
            self._scan(ui, rect)
        if ui.icon_button("qr:back", (rect.x + ui.dp(24), rect.y + ui.dp(24)), "back", 40, (255, 255, 255), (20, 20, 26)):
            self.shell.back()
        if self.result is not None:
            self._show_result(ui, rect)

    def _scan(self, ui, rect):
        t = ui.t
        if self.stream is None and ui.now >= self.retry:
            cams = capture.list_cameras()
            if not cams:
                self.msg = "No camera connected"
                self.retry = ui.now + 2
            else:
                dev = cams[0][0]
                fmts = capture.formats(dev)
                size = capture.best_size(fmts, (640, 480))
                box = min(rect.w, rect.h, 480)
                out = (box, int(box * size[1] / float(size[0])))
                self.stream = capture.Stream(dev, size, out, fmts, fps=10)
                self.camera_active = True
                self.msg = None
        st = self.stream
        if st and not st.running and st.error:
            self.msg = st.error
            self._stop()
            self.retry = ui.now + 2
        if st and st.frame:
            img = pygame.image.frombuffer(st.frame, (st.out_w, st.out_h), "RGB")
            ui.surf.blit(img, img.get_rect(center=rect.center))
            if (self.task is None or self.task.done) and ui.now - self.last_try > 0.5:
                if self.task and self.task.done and self.task.result:
                    self.result = self.task.result
                    self._stop()
                    self.shell.sound.notify()
                    return
                self.last_try = ui.now
                try:
                    pygame.image.save(img, self.tmp)
                    self.task = util.Task(decode, self.tmp)
                except pygame.error:
                    pass
        elif self.msg:
            ui.label(self.msg, rect.centerx, rect.centery, 14, (220, 220, 230), True, anchor="c")
            ui.request_tick(self.retry + 0.05)
        else:
            ui.spinner(rect.center)
        # viewfinder
        s = int(min(rect.w, rect.h) * 0.55)
        vf = pygame.Rect(0, 0, s, s)
        vf.center = rect.center
        L = s // 5
        w = max(3, ui.dp(4))
        for (x, y, dx, dy) in ((vf.x, vf.y, 1, 1), (vf.right, vf.y, -1, 1), (vf.x, vf.bottom, 1, -1), (vf.right, vf.bottom, -1, -1)):
            pygame.draw.line(ui.surf, ui.t["accent"], (x, y), (x + dx * L, y), w)
            pygame.draw.line(ui.surf, ui.t["accent"], (x, y), (x, y + dy * L), w)
        ui.label("Point the camera at a QR code", rect.centerx, vf.bottom + ui.dp(20), 13, (240, 240, 245), anchor="c")

    def _show_result(self, ui, rect):
        t = ui.t
        s = self.result
        card = pygame.Rect(rect.x + ui.dp(16), rect.centery - ui.dp(110), rect.w - ui.dp(32), ui.dp(220))
        ui.blocker("qr:card", card)
        ui.card(card, t["surface"], 20)
        wifi_ = parse_wifi(s)
        url = s if re.match(r"https?://", s) else None
        kind = "Wi-Fi network" if wifi_ else "Link" if url else "Text"
        ui.label(kind, card.x + ui.dp(16), card.y + ui.dp(14), 16, t["text"], True)
        shown = ("Network: %s" % wifi_.get("S", "")) if wifi_ else s
        ui.paragraph(shown, pygame.Rect(card.x + ui.dp(16), card.y + ui.dp(44), card.w - ui.dp(32), ui.dp(100)), 13, t["text2"],
                     max_lines=5)
        bw = (card.w - ui.dp(44)) // 2
        y = card.bottom - ui.dp(54)
        if wifi_:
            if ui.button("qr:join", (card.x + ui.dp(16), y, bw, ui.dp(40)), "Join"):
                from ..network import wifi
                tk = util.Task(wifi.connect, wifi_.get("S", ""), wifi_.get("P", ""))
                self.toast("Connecting to %s…" % wifi_.get("S", ""))
                self.shell.launch("wifi")
        elif url:
            if ui.button("qr:open", (card.x + ui.dp(16), y, bw, ui.dp(40)), "Open"):
                self.shell.launch("browser", {"url": url})
        else:
            if ui.button("qr:copy", (card.x + ui.dp(16), y, bw, ui.dp(40)), "Copy"):
                clipboard.copy(s)
                self.toast("Copied")
        if ui.button("qr:again", (card.x + ui.dp(28) + bw, y, bw, ui.dp(40)), "Scan again", "tonal"):
            self.result = None
            self.task = None
