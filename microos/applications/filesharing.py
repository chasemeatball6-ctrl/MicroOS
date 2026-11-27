"""MOS File Sharing: turn the local web file server on/off, show the address,
PIN and a QR code to open it from a phone or computer on the same Wi-Fi."""
import pygame

from ..core import util
from ..launcher.appbase import App as BaseApp
from ..settings.form import Form
from . import filesharing_server as fss
from .qrgen import make_qr


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.qr = None
        self.qr_key = None

    def draw(self, ui, rect):
        t = ui.t
        content, _ = self.header(ui, rect, "File Sharing")
        f = Form(ui, content, "fs:form")
        on = fss.running()
        if f.row("Share files on this network", "Downloads, Pictures, Videos, Music, Documents", "filesharing", "toggle", on):
            (fss.stop if on else fss.start)(self.shell)
            on = fss.running()
        if on:
            u = fss.url()
            f.section("Open on another device")
            f.info("Address", u.split("?")[0])
            f.info("PIN", fss.STATE["pin"])
            f.info("Requests served", fss.STATE["requests"])
            size = min(f.w - ui.dp(40), ui.dp(220))
            if self.qr_key != (u, size):
                self.qr_key = (u, size)
                self.qr = make_qr(u, size)

            def draw_qr(r):
                if self.qr:
                    qr = self.qr.get_rect(center=r.center)
                    pygame.draw.rect(ui.surf, (255, 255, 255), qr.inflate(ui.dp(10), ui.dp(10)), border_radius=ui.dp(8))
                    ui.surf.blit(self.qr, qr)
            f.custom(size + ui.dp(20), draw_qr)
            f.text("Scan the code or type the address in a browser on the same Wi-Fi, then enter the PIN. Files you "
                   "upload arrive in Downloads. The status page also shows CPU temperature, memory and uptime for "
                   "remote monitoring.")
            f.text("Plain HTTP on your local network: turn sharing off when you are done, and don't use it on public Wi-Fi.",
                   color=t["warn"])
        else:
            f.text("When on, MicroOS runs a small web server (port %d) so phones and computers on the same network can "
                   "download and upload files." % self.settings["net.file_sharing_port"])
        f.finish()
