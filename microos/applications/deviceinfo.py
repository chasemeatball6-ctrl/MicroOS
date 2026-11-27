"""MOS Device Information: hardware, display, input devices, cameras, USB,
network, software versions.  Includes a copy-to-clipboard report."""
import platform

import pygame

from .. import VERSION, VERSION_NAME
from ..core import util, clipboard
from ..hardware import info
from ..launcher.appbase import App as BaseApp
from ..settings.form import Form
from ..storage import storage


class App(BaseApp):
    def __init__(self, shell, info_):
        super().__init__(shell, info_)
        self.task = util.Task(self.collect)

    def collect(self):
        sh = self.shell
        m = info.meminfo()
        d = [("Device", [("Model", info.model()), ("Architecture", platform.machine()), ("Memory", util.human_size(m["total"])),
                         ("CPU temperature", ("%.1f °C" % info.cpu_temp()) if info.cpu_temp() is not None else "n/a"),
                         ("SD card", util.human_size(storage.sd_info().get("size", 0)))]),
             ("Software", [("MicroOS", "%s (%s)" % (VERSION_NAME, VERSION)), ("Base system", info.os_release()),
                           ("Kernel", info.kernel()), ("Python", platform.python_version()),
                           ("pygame", __import__("pygame").version.ver), ("Uptime", util.human_time(info.uptime()))]),
             ("Display", [("Resolution", "%d × %d" % sh.backend.size), ("Rotation", "%d°" % sh.rotation),
                          ("Layout", sh.metrics.describe()), ("Output", sh.backend.name),
                          ("Backlight", sh.power.backlight or "none (software dimming)")]),
             ("Input devices", [(n, ", ".join(k)) for n, k, p in (sh.input.evdev.describe() if sh.input.evdev else [])] or
              [("Input", "simulator (SDL)")]),
             ("Cameras", [(n, d_) for d_, n in info.cameras()] or [("Camera", "none connected")]),
             ("USB devices", [(p, "%s %s:%s" % (mfr, v, pid)) for p, mfr, v, pid in info.usb_devices()] or [("USB", "none")]),
             ("Network", [("Hostname", info.hostname())] + [(i, ip) for i, ip in info.ip_addresses()] +
              [("Wi-Fi hardware", "yes" if info.wifi_present() else "no"), ("Bluetooth hardware", "yes" if info.bluetooth_present() else "no")])]
        return d

    def draw(self, ui, rect):
        content, act = self.header(ui, rect, "Device Info", [("copy", "copy"), ("refresh", "refresh")])
        if act == "refresh":
            self.task = util.Task(self.collect)
        if not self.task.done:
            ui.spinner(content.center)
            return
        data = self.task.result or []
        if act == "copy":
            clipboard.copy("\n".join("%s: %s" % (k, v) for _, rows in data for k, v in rows))
            self.toast("Report copied to clipboard")
        f = Form(ui, content, "di:form")
        for sec, rows in data:
            f.section(sec)
            for k, v in rows:
                f.info(k, v)
        f.finish()
