"""MOS Wi-Fi Manager (NetworkManager): on/off, scan, connect (with
password), saved networks, forget, share via QR, connection details."""
import pygame

from ..core import util
from ..hardware import info
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm, Alert
from ..network import wifi
from ..settings.form import Form


class App(BaseApp):
    def __init__(self, shell, info_):
        super().__init__(shell, info_)
        self.status = None
        self.nets = None
        self.saved = []
        self.task = None
        self.scan_task = None
        self.conn = None

    def open(self, intent=None):
        self.refresh()

    def resume(self):
        self.refresh()

    def refresh(self):
        def run():
            return wifi.status(), wifi.saved()
        self.task = util.Task(run)
        self.scan_task = util.Task(wifi.scan)

    def draw(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "Wi-Fi", [("refresh", "refresh")])
        if act == "refresh":
            self.refresh()
        if self.task and self.task.done:
            self.status, self.saved = self.task.result or ({}, [])
            self.task = None
        if self.scan_task and self.scan_task.done:
            self.nets = self.scan_task.result or []
            self.scan_task = None
        if self.conn and self.conn.done:
            ok, msg = self.conn.result or (False, self.conn.error)
            self.toast("Connected" if ok else "Connection failed: %s" % msg[-120:])
            if ok:
                self.notify("Wi-Fi connected", "")
            self.conn = None
            self.refresh()
        st_ = getattr(self, "share_task", None)
        if st_ and st_.done:
            self.share_task = None
            self.shell.launch("qrgen", {"text": st_.result or ""})
            return
        if not util.have("nmcli"):
            ui.empty(content, "wifi_off", "NetworkManager not available", "Wi-Fi management needs the network-manager package.")
            return
        if not info.wifi_present():
            ui.empty(content, "wifi_off", "No Wi-Fi adapter")
            return
        f = Form(ui, content, "wifi:form")
        st = self.status or {}
        on = st.get("enabled")
        if f.row("Use Wi-Fi", None, "wifi", "toggle", bool(on)):
            util.Task(wifi.set_enabled, not on)
            self.status = dict(st, enabled=not on)
            self.settings.set("net.wifi", not on)
            self.task = None
            self.shell.ui.request_tick(ui.now + 2)
        if st.get("ssid"):
            f.section("Connected")
            if f.row(st["ssid"], "%s · signal %s%%" % (st.get("ip") or "obtaining address…", st.get("signal")), "wifi", "chevron"):
                ssid = st["ssid"]
                self.shell.menu((ui.px, ui.py), [
                    ("Share with QR code", "qr", lambda: self._share(ssid)),
                    ("Disconnect", "close", lambda: (util.Task(wifi.disconnect), self.refresh())),
                    ("Forget", "trash", lambda: self._forget(ssid))], ssid)
        if self.conn:
            f.custom(ui.dp(40), lambda r: (ui.spinner((r.x + ui.dp(24), r.centery), 9),
                                           ui.label("Connecting…", r.x + ui.dp(44), r.centery, 13, t["text2"], anchor="ml")))
        f.section("Available networks")
        if self.nets is None:
            f.custom(ui.dp(50), lambda r: ui.spinner(r.center))
        elif not self.nets:
            f.text("No networks found. Pi Zero 2 W supports 2.4 GHz networks only.")
        for n in self.nets or []:
            if n["active"]:
                continue
            saved = n["ssid"] in self.saved
            sub = ("Saved · " if saved else "") + (n["security"] or "Open")
            if f.row(n["ssid"], sub, "wifi" if n["signal"] > 30 else "wifi_off", "%d%%" % n["signal"]):
                if saved or not n["security"]:
                    self.conn = util.Task(wifi.connect, n["ssid"], "")
                else:
                    self.shell.prompt("Password for %s" % n["ssid"], "", lambda pw, s=n["ssid"]: self._connect(s, pw),
                                      password=True, ok="Connect")
        if f.row("Add hidden network", None, "plus"):
            self.shell.prompt("Network name (SSID)", "", lambda s: self.shell.prompt(
                "Password (empty for open)", "", lambda pw: self._connect(s, pw), password=True))
        if self.saved:
            f.section("Saved networks")
            for s in self.saved:
                if f.row(s, "Tap to forget", "list", None):
                    self._forget(s)
        f.finish()

    def _connect(self, ssid, pw):
        self.conn = util.Task(wifi.connect, ssid, pw)

    def _forget(self, ssid):
        self.shell.dialog(Confirm("Forget %s?" % ssid, "You'll need the password to reconnect.", "Forget",
                                  lambda: (util.Task(wifi.forget, ssid), self.refresh()), danger=True))

    def _share(self, ssid):
        def run():
            return wifi.qr_payload(ssid, wifi.password(ssid) or "")
        self.share_task = util.Task(run)
