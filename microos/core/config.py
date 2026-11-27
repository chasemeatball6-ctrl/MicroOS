"""Persistent settings store.

Settings are a flat dict of dotted keys saved as JSON with an atomic
write-fsync-rename so an unexpected power loss never leaves a half-written
file (Part 6 / Part 18). Unknown keys fall back to DEFAULTS, so restoring
defaults is simply deleting keys.
"""
import json
import os
import threading
import time

from . import paths, log

L = log.get("config")

DEFAULTS = {
    # setup
    "setup.done": False,
    "device.name": "microos",
    "device.language": "en",
    "device.timezone": "UTC",
    # appearance
    "theme.mode": "dark",            # dark | light | contrast
    "theme.accent": "electric",      # key of themes.ACCENTS
    "theme.icon_shape": "squircle",  # squircle | circle | square | teardrop
    "theme.wallpaper": "builtin:aurora",
    "theme.font_scale": 1.0,         # large text: 1.25 / 1.5
    "theme.bold_text": False,
    "anim.enabled": True,
    "anim.speed": 1.0,
    # display
    "display.rotation": 0,           # 0/90/180/270 (degrees, clockwise)
    "display.rotation_lock": True,
    "display.scale": 1.0,            # user UI scaling multiplier
    "display.brightness": 80,        # percent
    "display.soft_dim": 0,           # software dimming % for screens without backlight
    "display.timeout": 60,           # seconds, 0 = never
    "display.screensaver": "off",    # off | clock
    "display.magnifier": False,
    "display.backend": "auto",       # auto | fb | kmsdrm
    "display.fb": "auto",            # framebuffer device
    # input
    "touch.calibration": [1.0, 0.0, 0.0, 0.0, 1.0, 0.0],
    "touch.swap_xy": False,
    "touch.invert_x": False,
    "touch.invert_y": False,
    "touch.follow_rotation": True,
    "touch.long_press_ms": 500,
    "touch.double_tap_ms": 300,
    "mouse.speed": 1.0,
    "mouse.pointer_size": 1.0,
    "mouse.left_handed": False,
    "mouse.natural_scroll": False,
    "keyboard.osk": "auto",          # auto | always | never
    "keyboard.sound": False,
    "keyboard.layout": "us",
    # navigation
    "nav.mode": "buttons",           # buttons | gestures
    "nav.edge_gestures": True,
    "statusbar.seconds": False,
    "statusbar.battery_percent": True,
    "clock.24h": True,
    "lock.pin": "",                  # salted sha256 "salt$hash"; empty = no PIN
    "lock.show_notifications": True,
    "lock.clock_style": "large",
    # sound
    "sound.volume": 60,
    "sound.notifications": True,
    "sound.startup": False,          # Part 5: disabled by default
    "sound.touch": False,
    # notifications
    "notify.dnd": False,
    "notify.history_days": 7,
    # power
    "power.saver": False,
    "power.low_memory_mode": "auto",  # auto | on | off
    "power.gpio_button": False,
    "power.button_short": "menu",     # menu | screen | sleep
    # network
    "net.wifi": True,
    "net.bluetooth": False,
    "net.file_sharing": False,
    "net.file_sharing_port": 8080,
    "net.ssh": False,
    "weather.city": "",
    "weather.lat": None,
    "weather.lon": None,
    "weather.units": "metric",
    # camera
    "camera.device": "auto",
    "camera.resolution": "640x480",
    "camera.preview_rotation": 0,
    "camera.mirror": False,
    "camera.timer": 0,
    "camera.allowed": True,
    # updates / backup
    "update.channel": "stable",
    "update.server": "",
    "update.auto_check": False,
    "backup.auto": False,
    "backup.keep": 3,
    "backup.last": 0,
    # developer
    "dev.enabled": False,
    "dev.show_fps": False,
    "dev.show_touches": False,
    # misc
    "browser.home": "https://example.com/",
    "startup.apps": [],
    "apps.hidden": [],
    "apps.favorites": [],
    "profile.current": "default",
}


class Settings:
    def __init__(self, path=None):
        self.path = path or os.path.join(paths.CONFIG_DIR, "settings.json")
        self.data = {}
        self.listeners = []
        self._lock = threading.Lock()
        self._dirty = False
        self._last_change = 0.0
        self.load()

    # ---- persistence -------------------------------------------------
    def load(self):
        try:
            with open(self.path) as f:
                d = json.load(f)
            if isinstance(d, dict):
                self.data = d
        except FileNotFoundError:
            self.data = {}
        except (OSError, ValueError) as e:
            L.warning("settings unreadable (%s); keeping a copy and using defaults", e)
            try:
                os.replace(self.path, self.path + ".corrupt")
            except OSError:
                pass
            self.data = {}

    def save(self):
        with self._lock:
            atomic_write_json(self.path, self.data)
            self._dirty = False

    def flush_if_dirty(self, min_age=1.0):
        """Save deferred changes (called from the main loop)."""
        if self._dirty and time.monotonic() - self._last_change >= min_age:
            self.save()

    # ---- access -----------------------------------------------------
    def get(self, key, default=None):
        if key in self.data:
            return self.data[key]
        if key in DEFAULTS:
            return DEFAULTS[key]
        return default

    __getitem__ = get

    def set(self, key, value, defer=False):
        if self.get(key) == value and key in self.data:
            return
        self.data[key] = value
        self._last_change = time.monotonic()
        if defer:
            self._dirty = True
        else:
            self.save()
        for fn in list(self.listeners):
            try:
                fn(key, value)
            except Exception:  # listeners must never break settings
                L.exception("settings listener failed")

    def reset(self, prefix=""):
        """Restore defaults for every key starting with prefix ('' = all)."""
        keep = {"setup.done", "device.name", "device.timezone", "device.language"} if prefix == "" else set()
        for k in list(self.data):
            if k.startswith(prefix) and k not in keep:
                del self.data[k]
        self.save()
        for fn in list(self.listeners):
            fn("*", None)

    def on_change(self, fn):
        self.listeners.append(fn)


def atomic_write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    try:  # make the rename durable
        fd = os.open(os.path.dirname(path), os.O_RDONLY)
        os.fsync(fd)
        os.close(fd)
    except OSError:
        pass


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default
