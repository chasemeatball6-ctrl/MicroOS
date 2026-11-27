"""Screenshots at 1920x1080 (landscape monitor)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MOS_CAMERA_TEST"] = "1"
from sim import make_shell, Script
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/mos-shots/1080p"
W, H = 1920, 1080
sh, home = make_shell((W, H))
sh.boot.MIN_TIME = 1.2
def notif(s):
    s.notifications.post("downloads", "Download complete", "holiday-photos.zip")
    s.notifications.post("camera", "Camera connected", "USB 2.0 HD Camera")
    s.notifications.banner = None
steps = [("wait", 0.5), ("shot", "01_boot"), ("until", lambda s: s.mode == "lock", 10), ("call", notif), ("wait", 0.2), ("shot", "02_lock"),
         ("call", lambda s: s.unlock()), ("wait", 0.4), ("shot", "03_home"),
         ("call", lambda s: s.home.open_drawer()), ("wait", 0.7), ("shot", "04_drawer"), ("call", lambda s: s.home.close_overlays()), ("wait", 0.6),
         ("call", lambda s: (s.shade.open(), setattr(s.shade, "expanded", True))), ("wait", 0.7), ("shot", "05_quick_settings"),
         ("call", lambda s: s.shade.close()), ("wait", 0.7),
         ("call", lambda s: s.launch("settings")), ("wait", 0.3), ("shot", "06_settings"),
         ("call", lambda s: s.launch("files")), ("wait", 0.3), ("shot", "07_files"),
         ("call", lambda s: s.launch("store")), ("wait", 0.3), ("shot", "08_app_store"),
         ("call", lambda s: s.launch("camera")), ("wait", 2.5), ("shot", "09_camera"),
         ("call", lambda s: s.launch("calculator")), ("wait", 0.3), ("shot", "10_calculator"),
         ("call", lambda s: s.toggle_recents()), ("wait", 0.4), ("shot", "11_recents"), ("call", lambda s: s.go_home()), ("wait", 0.3),
         ("call", lambda s: s.open_power_menu()), ("wait", 0.2), ("shot", "12_power_menu")]
sh.run(Script(steps, OUT))
print("done")
