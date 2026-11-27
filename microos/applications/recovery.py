"""MOS Recovery: diagnostics, repair, logs, resets, safe mode, factory
version reinstall.  Also the main screen of recovery mode (booted from the
power menu, automatically after repeated interface failures, or by putting
a file named `microos-recovery` on the boot partition)."""
import pygame

from ..core import util, priv
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm, Alert
from ..recovery import tools, backup
from ..settings.form import Form

DIAG = [("startup", "Startup diagnosis", "warning", tools.startup_report),
        ("disk", "Disk space", "sdcard", tools.disk_report),
        ("memory", "Memory", "monitor", tools.memory_report),
        ("display", "Display", "display", tools.display_report),
        ("input", "Touch, mouse & keyboard", "touch", None),
        ("usb", "USB devices", "usb", tools.usb_report),
        ("camera", "Camera", "camera", tools.camera_report),
        ("network", "Network", "wifi", tools.network_report),
        ("logs", "System logs", "list", tools.logs)]


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.report = None
        self.report_title = ""
        self.task = None
        self.boot_mode = False

    def open(self, intent=None):
        if intent:
            self.boot_mode = bool(intent.get("boot"))
            if intent.get("page") == "logs":
                self.run_diag("System logs", tools.logs)

    def back(self):
        if self.report is not None or self.task:
            self.report = None
            self.task = None
            return True
        return self.boot_mode   # in recovery mode there is nothing behind this screen

    def run_diag(self, title, fn):
        self.report_title = title
        self.report = None
        self.task = util.Task(fn) if fn else util.Task(lambda: tools.input_report(self.shell))

    def draw(self, ui, rect):
        t = ui.t
        if self.task and self.task.done:
            self.report = self.task.result if not self.task.error else "Error: %s" % self.task.error
            self.task = None
        if self.report is not None or self.task:
            content, act = self.header(ui, rect, self.report_title, [("copy", "copy")])
            if act == "copy" and self.report:
                from ..core import clipboard
                clipboard.copy(self.report)
                self.toast("Copied")
            if self.task:
                ui.spinner(content.center)
                return
            lines = self.report.splitlines() or [""]
            fs = ui.sp(11)
            lh = ui.text.height(fs, mono=True)
            wrapped = []
            maxw = content.w - ui.dp(16)
            for ln in lines:
                wrapped += ui.text.wrap(ln, fs, maxw, mono=True) or [""]
            off = ui.scroll_begin("rec:rep", content, len(wrapped) * lh + ui.dp(16))
            y = content.y + ui.dp(8) - off
            first = max(0, off // lh - 1)
            for i, ln in enumerate(wrapped):
                yy = y + i * lh
                if content.y - lh <= yy <= content.bottom:
                    ui.surf.blit(ui.text.render(ln, fs, t["text"], mono=True), (content.x + ui.dp(8), yy))
            ui.scroll_end("rec:rep", len(wrapped) * lh + ui.dp(16))
            return
        title = "MOS Recovery" if self.boot_mode else "Recovery"
        content, _ = self.header(ui, rect, title, back=not self.boot_mode)
        f = Form(ui, content, "rec:form")
        if self.boot_mode:
            f.text("Recovery mode. Use touch, a mouse, or a keyboard (Tab / arrows to move, Enter to select).",
                   color=t["warn"])
            i = f.buttons([("Restart normally", "filled"), ("Safe mode", "tonal"), ("Shut down", "outline")])
            if i == 0:
                self._clear_and("reboot")
            elif i == 1:
                self._clear_and("reboot-safe")
            elif i == 2:
                self._clear_and("poweroff")
        f.section("Diagnose")
        for key, label, icon, fn in DIAG:
            if f.row(label, None, icon):
                self.run_diag(label, fn)
        f.section("Repair")
        if f.row("Repair app configuration", "Fix damaged settings, layout, database; clear caches", "recovery"):
            self.run_diag("Repair report", tools.repair_config)
        if f.row("Reset interface settings", "Theme, scaling, input, home layout", "palette"):
            self.shell.dialog(Confirm("Reset interface settings?", "", "Reset",
                                      lambda: self.run_diag("Reset", tools.reset_interface)))
        if f.row("Restore default theme", None, "moon"):
            self.run_diag("Reset", tools.reset_theme)
        if f.row("Check SD card on next boot", "Runs a full filesystem check", "sdcard"):
            self.run_diag("Filesystem check", tools.schedule_fsck)
        f.section("Restore")
        backs = backup.list_backups()
        if f.row("Restore a backup", "%d backup(s) found" % len(backs), "backup"):
            self.shell.launch("backup")
        if f.row("Reset all MicroOS settings", "Files are kept", "refresh"):
            self.shell.dialog(Confirm("Reset all settings?", "", "Reset", lambda: self.run_diag("Reset", tools.reset_all_settings),
                                      danger=True))
        if f.row("Reinstall MicroOS", "Return the system software to the version that shipped on the image", "update"):
            self.shell.dialog(Confirm("Reinstall MicroOS?", "Installed updates are removed; your files and settings are kept. "
                                      "To erase everything use Factory reset; to rewrite the whole SD card, re-flash the image.",
                                      "Reinstall", self._reinstall, danger=True))
        if f.row("Factory reset", "Erase all user data", "trash", danger=True):
            self.shell.dialog(Confirm("Factory reset?", "All files, settings and Wi-Fi networks are erased.", "Erase everything",
                                      self._factory, danger=True))
        f.section("Maintenance")
        if f.row("Terminal", "Linux shell", "terminal"):
            self.shell.launch("terminal")
        if f.row("Enable SSH maintenance", "Log in from another computer as user mos", "link"):
            rc, out, err = priv.call("ssh", "on")
            self.toast("SSH enabled" if rc == 0 else "Failed: %s" % (err or out).strip()[:60])
        f.text("Without a working screen: create an empty file named microos-recovery on the SD card's boot "
               "partition from any computer, and MicroOS starts in recovery mode with a text menu usable from a "
               "USB keyboard. See recovery_instructions.md.")
        f.finish()

    def _clear_and(self, action):
        priv.call("recovery-clear")
        self.shell.show_system_screen("restart" if action != "poweroff" else "shutdown")
        rc, out, err = priv.call(action)
        if rc != 0:
            self.shell.running = False

    def _reinstall(self):
        ok, msg = tools.reinstall_factory()
        if ok:
            self.shell.show_system_screen("restart")
            self.shell.running = False
        else:
            self.shell.dialog(Alert("Reinstall failed", msg))

    def _factory(self):
        rc, out, err = priv.call("factory-reset", timeout=120)
        if rc == 0:
            self.shell.show_system_screen("restart")
            priv.call("reboot")
        else:
            self.shell.dialog(Alert("Factory reset failed", (err or out).strip()[:200]))
