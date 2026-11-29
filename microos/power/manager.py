"""Power management (Part 6).

* backlight brightness (sysfs) where the panel supports it, otherwise a
  software dimming overlay as the closest practical alternative
* screen timeout -> dim -> screen off (framebuffer blank) -> lock
* power-saving mode (lower frame rate, no animations, CPU governor)
* battery status if a kernel power_supply driver exists
* safe shutdown / restart via the privileged helper, after drawing the
  shutdown / restart screen

Software cannot switch a completely unpowered Pi on; see docs/hardware.md
for the physical switch (option A) and GPIO3 button (option B) wiring.
"""
import glob
import os
import time

from ..core import util, priv, log

L = log.get("power")


class PowerManager:
    def __init__(self, shell):
        self.shell = shell
        self.s = shell.settings
        self.backlight = None
        self.max_brightness = 0
        self.screen_on = True
        self.dimmed = False
        self.last_activity = time.monotonic()
        self.detect()

    def detect(self):
        for d in sorted(glob.glob("/sys/class/backlight/*")):
            mx = util.read_file(d + "/max_brightness", "0")
            if mx.isdigit() and int(mx) > 0:
                self.backlight = d
                self.max_brightness = int(mx)
                break
        L.info("backlight: %s", self.backlight or "none (software dimming)")

    @property
    def has_backlight(self):
        return self.backlight is not None and os.access(self.backlight + "/brightness", os.W_OK)

    def apply_brightness(self, pct=None):
        pct = self.s["display.brightness"] if pct is None else pct
        if self.has_backlight:
            val = max(1, int(self.max_brightness * pct / 100.0))
            try:
                with open(self.backlight + "/brightness", "w") as f:
                    f.write(str(val))
            except OSError as e:
                L.warning("brightness: %s", e)

    def set_brightness(self, pct):
        pct = int(util.clamp(pct, 5, 100))
        self.s.set("display.brightness", pct, defer=True)
        self.apply_brightness(pct)

    def soft_dim_alpha(self):
        """Alpha of the black overlay used when there is no backlight control."""
        a = 0
        if not self.has_backlight:
            # HDMI monitors have their own brightness buttons: software dimming (which costs a
            # full-screen blend every frame) only starts below 70 %
            a = int(max(0, 70 - self.s["display.brightness"]) * 2.6)
        a = max(a, int(self.s["display.soft_dim"] * 2.0))
        if self.dimmed:
            a = max(a, 150)
        return min(a, 200)

    # --- activity / timeout ----------------------------------------------
    def activity(self):
        self.last_activity = time.monotonic()
        if self.dimmed:
            self.dimmed = False
            self.apply_brightness()

    def deadline(self):
        to = self.s["display.timeout"]
        if not to or not self.screen_on:
            return None
        if self.shell.keep_screen_on():
            return None
        return self.last_activity + (to if self.dimmed else max(5, to - 5))

    def tick(self):
        to = self.s["display.timeout"]
        if not to or not self.screen_on or self.shell.keep_screen_on():
            return
        idle = time.monotonic() - self.last_activity
        if idle >= to:
            if self.s["display.screensaver"] == "clock":
                self.shell.start_screensaver()
            else:
                self.screen_off()
        elif idle >= max(5, to - 5) and not self.dimmed:
            self.dimmed = True
            if self.has_backlight:
                self.apply_brightness(max(5, self.s["display.brightness"] // 4))
            self.shell.wake()

    def screen_off(self):
        if not self.screen_on:
            return
        self.screen_on = False
        self.dimmed = False
        self.shell.on_screen_off()
        if self.has_backlight:
            try:
                with open(self.backlight + "/bl_power", "w") as f:
                    f.write("4")
            except OSError:
                pass
        self.shell.backend.blank(True)
        self.set_governor("powersave")

    def screen_on_(self):
        if self.screen_on:
            return
        self.screen_on = True
        self.shell.backend.blank(False)
        if self.has_backlight:
            try:
                with open(self.backlight + "/bl_power", "w") as f:
                    f.write("0")
            except OSError:
                pass
            self.apply_brightness()
        if not self.s["power.saver"]:
            self.set_governor("ondemand")
        self.activity()

    def set_governor(self, gov):
        if priv.available():
            util.bg(priv.call, "cpu-governor", gov)

    def set_saver(self, on):
        self.s.set("power.saver", bool(on))
        self.set_governor("powersave" if on else "ondemand")

    # --- battery ------------------------------------------------------------
    def battery(self):
        for d in glob.glob("/sys/class/power_supply/*"):
            if util.read_file(d + "/type") == "Battery":
                cap = util.read_file(d + "/capacity", "")
                st = util.read_file(d + "/status", "")
                if cap.isdigit():
                    return int(cap), st == "Charging"
        return None

    # --- shutdown / restart ------------------------------------------------
    def shutdown(self, mode="poweroff"):
        """mode: poweroff | reboot | recovery | safe"""
        self.shell.show_system_screen({"poweroff": "shutdown", "reboot": "restart",
                                       "recovery": "recovery", "safe": "restart"}[mode])
        self.shell.settings.save()
        self.shell.save_session()
        if not priv.available():
            L.info("simulator: would %s", mode)
            self.shell.running = False
            return
        action = {"poweroff": "poweroff", "reboot": "reboot", "recovery": "reboot-recovery", "safe": "reboot-safe"}[mode]
        priv.call(action)
