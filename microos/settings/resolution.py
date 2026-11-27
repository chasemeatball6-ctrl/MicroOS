"""Manual screen resolution for HDMI screens (Settings > Display > Screen resolution).

The mode is set on the kernel command line (video=HDMI-A-1:WxHM@60), which needs a
restart. Safety net: the previous command line is kept, and after the restart the
user must confirm the new mode within 20 s; otherwise it is reverted. If the system
does not come up at all, mos-bootcfg reverts it on the following boot.
"""
import os
import re
import time

import pygame

from ..core import priv, paths
from ..launcher.dialogs import Dialog, Confirm, Prompt

OPTIONS = [("auto", "Automatic (recommended)"), ("640x480", "640 × 480"), ("800x480", "800 × 480"),
           ("800x600", "800 × 600"), ("1024x600", "1024 × 600"), ("1024x768", "1024 × 768"),
           ("1280x720", "1280 × 720 (HD)"), ("1280x800", "1280 × 800"), ("1366x768", "1366 × 768"),
           ("1600x900", "1600 × 900"), ("1920x1080", "1920 × 1080 (Full HD)"), ("custom", "Custom…")]
PENDING = os.path.join(paths.BOOT_DIR, "microos-res-pending")
CMDLINE = os.path.join(paths.BOOT_DIR, "cmdline.txt")


def configured():
    try:
        with open(CMDLINE) as f:
            m = re.search(r"video=HDMI-A-1:(\d+x\d+)", f.read())
        return m.group(1) if m else None
    except OSError:
        return None


def choose(shell, value):
    if value == "custom":
        shell.prompt("Custom resolution", "1280x720", lambda v: choose(shell, v.strip().lower().replace(" ", "")),
                     placeholder="width x height, e.g. 1280x720")
        return
    if value != "auto" and not re.fullmatch(r"\d{3,4}x\d{3,4}", value):
        shell.toast("Use the form 1280x720")
        return
    label = "automatic" if value == "auto" else value.replace("x", " × ")

    def apply():
        rc, out, err = priv.call("set-resolution", value)
        if rc != 0:
            shell.toast("Could not change the resolution: %s" % (err or out).strip()[:80])
            return
        shell.power.shutdown("reboot")
    shell.dialog(Confirm("Use %s?" % label, "MicroOS restarts to switch the screen mode. You'll be asked to keep it; "
                         "if you don't answer within 20 seconds it switches back.", "Restart now", apply))


class KeepDialog(Dialog):
    """Shown after a restart with a new, unconfirmed resolution."""

    def __init__(self, shell, seconds=20):
        self.shell = shell
        self.deadline = time.monotonic() + seconds

    def draw(self, ui, screen):
        t = ui.t
        ui.rect(screen, t["scrim"])
        ui.blocker("res:scrim", screen)
        left = int(self.deadline - time.monotonic()) + 1
        r = self.card_rect(ui, screen, ui.dp(190))
        ui.blocker("res:card", r)
        ui.card(r, t["surface"], 20)
        ui.label("Keep this resolution?", r.x + ui.dp(20), r.y + ui.dp(18), 17, t["text"], True)
        W, H = self.shell.backend.size
        ui.label("Screen is now %d × %d. Going back in %d s." % (W, H, max(0, left)), r.x + ui.dp(20), r.y + ui.dp(54), 13,
                 t["text2"], maxw=r.w - ui.dp(40))
        bw = (r.w - ui.dp(52)) // 2
        by = r.bottom - ui.dp(60)
        if ui.button("res:revert", (r.x + ui.dp(20), by, bw, ui.dp(44)), "Go back", "tonal") or left <= 0 or \
                any(k.key == "esc" for k in ui.keys):
            self.close()
            priv.call("resolution-revert")
            self.shell.power.shutdown("reboot")
            return
        if ui.button("res:keep", (r.x + ui.dp(32) + bw, by, bw, ui.dp(44)), "Keep") or any(k.key == "enter" for k in ui.keys):
            self.close()
            priv.call("resolution-confirm")
            self.shell.toast("Resolution saved")
        ui.request_tick(ui.now + 0.5)


def check_pending(shell):
    if os.path.exists(PENDING):
        shell.dialog(KeepDialog(shell))
