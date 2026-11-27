"""OS experience screenshots: boot, wizard, lock, PIN, home, folders, edit, search, shade, keyboard, power."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import make_shell, Script, swipe
from microos.core import util
W, H = (int(v) for v in sys.argv[1].split("x"))
OUT = sys.argv[2]
sh, home = make_shell((W, H), settings_over={"lock.pin": util.hash_pin("1234")})
sh.boot.MIN_TIME = 3.0
n = [0]
def shot(name):
    n[0] += 1
    return ("shot", "%02d_%s" % (n[0], name))
def notifs(s):
    s.notifications.post("camera", "Camera connected", "USB 2.0 HD Camera")
    s.notifications.post("downloads", "Download complete", "holiday-photos.zip")
    s.notifications.post("clock", "Alarm 07:30", "Wake up")
    s.notifications.banner = None
steps = [("wait", 0.25), shot("boot_logo"), ("wait", 1.2), shot("boot_loading"),
         ("until", lambda s: s.mode == "lock", 10), ("call", lambda s: s.start_wizard()), ("wait", 0.2)]
for i, page in enumerate(["welcome", "language", "timezone", "wifi", "name", "orientation", "touch", "camera", "theme", "pin", "finish"]):
    steps += [("call", lambda s, i=i: setattr(s.wizard, "i", i)), ("wait", 1.0 if page == "wifi" else 0.25), shot("wizard_%s" % page)]
steps += [("call", lambda s: (s.finish_wizard(), setattr(s, "mode", "lock"), s.lock.reset())), ("call", notifs), ("wait", 0.3), shot("lock_screen"),
          ("call", lambda s: setattr(s.lock, "pad", True)), ("wait", 0.2), shot("pin_pad"),
          ("call", lambda s: setattr(s.lock, "pin", "12")), ("wait", 0.1), shot("pin_typing"),
          ("call", lambda s: (s.lock.reset(), s.unlock())), ("wait", 0.4), shot("home_page_1"),
          ("call", lambda s: s.notifications.post("downloads", "Download complete", "song.mp3")), ("wait", 0.4), shot("notification_banner"),
          ("call", lambda s: setattr(s.notifications, "banner", None)),
          ("call", lambda s: setattr(s.home, "target_page", 1)), ("wait", 0.8), shot("home_page_2"),
          ("call", lambda s: setattr(s.home, "folder", next((pi, ii) for pi, p in enumerate(s.home.layout["pages"]) for ii, it in enumerate(p) if it["t"] == "folder"))),
          ("wait", 0.2), shot("folder_open"), ("call", lambda s: setattr(s.home, "folder", None)),
          ("call", lambda s: (setattr(s.home, "target_page", 0), setattr(s.home, "edit", True))), ("wait", 0.8), shot("home_edit_mode"),
          ("call", lambda s: setattr(s.home, "edit", False)),
          ("call", lambda s: s.home.open_drawer()), ("wait", 0.7), shot("app_drawer"),
          ("call", lambda s: setattr(s.home, "drawer_cat", "Media")), ("wait", 0.2), shot("app_drawer_media"),
          ("call", lambda s: (setattr(s.home, "drawer_cat", "All"), setattr(s.home, "drawer_search", "cam"))), ("wait", 0.2), shot("search_cam"),
          ("call", lambda s: (setattr(s.home, "drawer_search", "wifi"))), ("wait", 0.2), shot("search_wifi"),
          ("call", lambda s: s.home.close_overlays()), ("wait", 0.6),
          ("call", lambda s: (s.shade.open(), setattr(s.shade, "expanded", False))), ("wait", 0.7), shot("quick_settings"),
          ("call", lambda s: setattr(s.shade, "expanded", True)), ("wait", 0.3), shot("quick_settings_expanded"),
          ("call", lambda s: s.shade.close()), ("wait", 0.7),
          ("call", lambda s: s.launch("notes")), ("call", lambda s: s.apps["notes"]._new()), ("wait", 0.3),
          ("call", lambda s: setattr(s.input, "last_touch_time", time.monotonic() + 100)), ("wait", 0.3), shot("on_screen_keyboard"),
          ("call", lambda s: setattr(s.ui, "focus", None)),
          ("call", lambda s: (s.launch("calculator"), s.launch("settings"), s.launch("gallery"))), ("wait", 0.3),
          ("call", lambda s: s.toggle_recents()), ("wait", 0.4), shot("recent_apps"), ("call", lambda s: s.go_home()), ("wait", 0.3),
          ("call", lambda s: s.open_power_menu()), ("wait", 0.2), shot("power_menu"), ("call", lambda s: s.dialogs.clear()),
          ("call", lambda s: s.power.screen_off() if False else None),
          ("call", lambda s: s.settings.set("theme.mode", "light")), ("wait", 0.3), shot("home_light_theme"),
          ("call", lambda s: (s.settings.set("theme.mode", "dark"), s.settings.set("theme.accent", "purple"), s.settings.set("theme.wallpaper", "builtin:sunrise"))),
          ("wait", 0.3), shot("home_purple_sunrise"),
          ("call", lambda s: s.show_system_screen("shutdown")), ("call", lambda s: __import__("pygame").image.save(s.backend.frame, os.path.join(OUT, "%02d_shutdown_screen.png" % (n[0] + 1))))]
sh.run(Script(steps, OUT))
print("shots:", n[0] + 1)
