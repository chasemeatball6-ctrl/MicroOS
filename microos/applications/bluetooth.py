"""MOS Bluetooth Manager (BlueZ): power, scan, pair (Just Works / no PIN
devices such as keyboards, mice, speakers), connect, disconnect, forget."""
import pygame

from ..core import util
from ..hardware import info
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm
from ..network import bt
from ..settings.form import Form


class App(BaseApp):
    def __init__(self, shell, info_):
        super().__init__(shell, info_)
        self.powered = None
        self.paired = []
        self.found = []
        self.task = None
        self.scan_task = None
        self.op = None

    def open(self, intent=None):
        self.refresh()

    def refresh(self):
        def run():
            p = bt.powered()
            paired = []
            for d in bt.devices("Paired"):
                d.update(bt.info(d["mac"]))
                paired.append(d)
            return p, paired
        self.task = util.Task(run)

    def draw(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "Bluetooth", [("refresh", "refresh")])
        if act == "refresh":
            self.refresh()
        if not info.bluetooth_present() or not bt.available():
            ui.empty(content, "bt_off", "No Bluetooth controller", "Bluetooth needs bluez and the Pi's onboard radio enabled.")
            return
        if self.task and self.task.done:
            self.powered, self.paired = self.task.result or (None, [])
            self.task = None
        if self.scan_task and self.scan_task.done:
            known = {d["mac"] for d in self.paired}
            self.found = [d for d in (self.scan_task.result or []) if d["mac"] not in known]
            self.scan_task = None
        if self.op and self.op.done:
            self.toast(str(self.op.result) if not self.op.error else self.op.error)
            self.op = None
            self.refresh()
        f = Form(ui, content, "bt:form")
        if f.row("Bluetooth", None, "bluetooth", "toggle", bool(self.powered)):
            on = not self.powered
            self.powered = on
            self.settings.set("net.bluetooth", on)
            self.op = util.Task(lambda: "Bluetooth on" if bt.set_power(on) else "Bluetooth off")
        if not self.powered:
            f.text("Turn Bluetooth on to pair keyboards, mice, gamepads and speakers.")
            f.finish()
            return
        f.section("Paired devices")
        if not self.paired:
            f.text("No paired devices.")
        for d in self.paired:
            sub = "Connected" if d.get("connected") else "Not connected"
            if f.row(d["name"], sub, "bluetooth", "chevron"):
                mac = d["mac"]
                self.shell.menu((ui.px, ui.py), [
                    ("Disconnect" if d.get("connected") else "Connect", "link",
                     lambda: setattr(self, "op", util.Task(lambda: "Done" if (bt.disconnect(mac) if d.get("connected") else bt.connect(mac))
                                                           else "Failed"))),
                    ("Forget", "trash", lambda: self.shell.dialog(Confirm("Forget %s?" % d["name"], "", "Forget",
                                                                          lambda: setattr(self, "op", util.Task(lambda: "Removed" if bt.remove(mac) else "Failed")),
                                                                          danger=True)))], d["name"])
        f.section("Available devices")
        if self.scan_task:
            f.custom(ui.dp(40), lambda r: (ui.spinner((r.x + ui.dp(24), r.centery), 9),
                                           ui.label("Scanning for 8 seconds…", r.x + ui.dp(44), r.centery, 13, t["text2"], anchor="ml")))
        elif f.button("Scan for devices", icon="search"):
            self.scan_task = util.Task(bt.scan, 8)
        for d in self.found:
            if f.row(d["name"], d["mac"], "bluetooth", "Pair"):
                mac = d["mac"]
                self.op = util.Task(lambda: "Paired" if bt.pair(mac)[0] else "Pairing failed (devices that need a PIN "
                                    "must be paired from the Terminal with bluetoothctl)")
        if self.op:
            f.custom(ui.dp(40), lambda r: ui.spinner(r.center, 10))
        f.finish()
