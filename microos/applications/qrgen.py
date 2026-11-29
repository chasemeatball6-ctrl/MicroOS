"""MOS QR Generator: text / link / Wi-Fi QR codes (rendered by qrencode),
including sharing the currently connected Wi-Fi network."""
import io
import os
import time

import pygame

from ..core import util, paths
from ..launcher.appbase import App as BaseApp
from ..network import wifi


def make_qr(text, size_px):
    rc = None
    try:
        import subprocess
        p = subprocess.run(["qrencode", "-o", "-", "-t", "PNG", "-m", "2", "-s", "8", text], capture_output=True, timeout=10)
        if p.returncode != 0:
            return None
        img = pygame.image.load(io.BytesIO(p.stdout), "qr.png")
        return pygame.transform.scale(img, (size_px, size_px))
    except (OSError, pygame.error, FileNotFoundError):
        return None


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.mode = "text"
        self.text = ""
        self.ssid = ""
        self.pw = ""
        self.img = None
        self.img_key = None
        self.wifi_task = None

    def payload(self):
        if self.mode == "wifi":
            return wifi.qr_payload(self.ssid, self.pw) if self.ssid else ""
        return self.text

    def open(self, intent=None):
        if intent and intent.get("text"):
            self.text = intent["text"]

    def draw(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "QR Generator", [("save", "download")])
        land = content.w > content.h * 1.1
        if land:
            form = pygame.Rect(content.x + ui.dp(8), content.y, int(content.w * 0.5) - ui.dp(12), content.h)
            out = pygame.Rect(form.right + ui.dp(8), content.y, content.right - form.right - ui.dp(16), content.h)
        else:
            form = pygame.Rect(content.x + ui.dp(8), content.y, content.w - ui.dp(16), ui.dp(150))
            out = pygame.Rect(content.x + ui.dp(8), form.bottom, content.w - ui.dp(16), content.bottom - form.bottom)
        self.mode = ui.segmented("qrg:mode", (form.x, form.y, form.w, ui.dp(36)), [("text", "Text / link"), ("wifi", "Wi-Fi")],
                                 self.mode)
        y = form.y + ui.dp(44)
        if self.mode == "text":
            self.text, _ = ui.text_field("qrg:text", (form.x, y, form.w, ui.dp(42)), self.text, "Text or https:// link")
        else:
            self.ssid, _ = ui.text_field("qrg:ssid", (form.x, y, form.w, ui.dp(42)), self.ssid, "Network name (SSID)")
            self.pw, _ = ui.text_field("qrg:pw", (form.x, y + ui.dp(48), form.w, ui.dp(42)), self.pw, "Password", password=True)
            if ui.button("qrg:cur", (form.x, y + ui.dp(96), form.w, ui.dp(36)), "Use current network", "tonal", icon="wifi"):
                self.wifi_task = util.Task(self._current)
            if self.wifi_task and self.wifi_task.done:
                r = self.wifi_task.result
                if r:
                    self.ssid, self.pw = r
                else:
                    self.toast("Not connected, or password not available")
                self.wifi_task = None
        payload = self.payload()
        size = int(min(out.w, out.h) * 0.86)
        key = (payload, size)
        if payload and key != self.img_key:
            self.img_key = key
            self.img = make_qr(payload, size)
            if self.img is None:
                self.toast("qrencode is not installed")
        if payload and self.img:
            r = self.img.get_rect(center=out.center)
            pygame.draw.rect(ui.surf, (255, 255, 255), r.inflate(ui.dp(8), ui.dp(8)), border_radius=ui.dp(8))
            ui.surf.blit(self.img, r)
        else:
            ui.empty(out, "qr", "Enter text to create a QR code")
        if act == "save" and not (payload and self.img):
            self.toast("Enter the text or details for the QR code first")
        if act == "save" and payload and self.img:
            path = os.path.join(paths.USER_DIRS["Pictures"], time.strftime("QR_%Y%m%d_%H%M%S.png"))
            pygame.image.save(self.img, path)
            self.toast("Saved to Pictures")

    def _current(self):
        st = wifi.status()
        if not st.get("ssid"):
            return None
        return st["ssid"], wifi.password(st["ssid"]) or ""
