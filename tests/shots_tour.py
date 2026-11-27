"""Big screenshot tour at 1920x1080 (tablet mode)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MOS_CAMERA_TEST"] = "1"
from sim import make_shell, Script
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/mos-shots/tour"
sh, home = make_shell((1920, 1080))
from microos.settings.app import CATEGORIES
from microos.store import catalog
from microos.database import db
import time
def seed(s):
    db.x("INSERT INTO notes(title, body, pinned, updated) VALUES('Shopping', 'Milk, eggs, bread, coffee', 1, ?)", (time.time(),))
    db.x("INSERT INTO notes(title, body, updated) VALUES('Pi project ideas', 'Weather station\\nPhoto frame\\nRetro console', ?)", (time.time(),))
    db.x("INSERT INTO contacts(name, phone, email, favorite) VALUES('Alex Morgan', '+44 7700 900123', 'alex@example.com', 1)")
    db.x("INSERT INTO contacts(name, phone, email) VALUES('Sam Lee', '+44 7700 900456', 'sam@example.com')")
    db.x("INSERT INTO events(day, time, title) VALUES(date('now'), '14:00', 'Dentist')")
    db.x("INSERT INTO alarms(hhmm, label, days) VALUES('07:30', 'Wake up', '0,1,2,3,4')")
    s.notifications.post("downloads", "Download complete", "holiday-photos.zip")
    s.notifications.banner = None
    s.settings.set("dev.enabled", True)
n = [0]
def shot(name):
    n[0] += 1
    return ("shot", "%02d_%s" % (n[0], name))
steps = [("until", lambda s: s.mode == "lock", 10), ("call", seed), ("call", lambda s: s.unlock()), ("wait", 0.3),
         ("call", lambda s: s.launch("settings")), ("wait", 0.2)]
for key, name, icon, sub in CATEGORIES:
    steps += [("call", lambda s, k=key: (setattr(s.apps["settings"], "cat", k), setattr(s.apps["settings"], "sub", None),
                                       s.ui.scroll_reset("set:page"))), ("wait", 1.5 if key == "network" else 0.15), shot("settings_" + key)]
from microos.settings import resolution
steps += [("call", lambda s: (setattr(s.apps["settings"], "cat", "display"), s.dialogs.append(__import__("microos.launcher.dialogs", fromlist=["x"]).Choice("Screen resolution (HDMI)", resolution.OPTIONS, "auto")))),
          ("wait", 0.2), shot("settings_resolution_picker"), ("call", lambda s: s.dialogs.clear()),
          ("call", lambda s: s.dialogs.append(resolution.KeepDialog(s, 18))), ("wait", 0.2), shot("resolution_keep_prompt"),
          ("call", lambda s: s.dialogs.clear())]
steps += [("call", lambda s: s.launch("store")), ("wait", 0.2), shot("store_discover"),
          ("call", lambda s: setattr(s.apps["store"], "detail", next(m for m in s.apps["store"].cat if m["id"] == "cast"))), ("wait", 0.2), shot("store_screen_cast_page"),
          ("call", lambda s: setattr(s.apps["store"], "detail", next(m for m in s.apps["store"].cat if m["id"] == "snake"))), ("wait", 0.2), shot("store_snake_page"),
          ("call", lambda s: setattr(s.apps["store"], "detail", None)),
          ("call", lambda s: [catalog.install_folder(m["_path"]) for m in s.apps["store"].cat] and (s.reload_apps(), s.apps["store"].refresh())),
          ("call", lambda s: setattr(s.apps["store"], "tab", "installed")), ("wait", 0.2), shot("store_installed"),
          ("call", lambda s: setattr(s.apps["store"], "tab", "own")), ("wait", 0.2), shot("store_add_your_own"),
          ("call", lambda s: s.launch("cast")), ("wait", 0.3), shot("screen_cast_waiting"),
          ("call", lambda s: s.launch("snake")), ("wait", 0.2), shot("snake"),
          ("call", lambda s: s.launch("sketchpad")), ("wait", 0.2), shot("sketchpad"),
          ("call", lambda s: s.launch("converter")), ("wait", 0.2), shot("unit_converter")]
for aid in ("wifi", "bluetooth", "browser", "notes", "contacts", "calendar", "clock", "music", "gallery", "files", "sysmon",
            "storage", "updates", "backup", "recovery", "filesharing", "appmanager", "deviceinfo", "weather", "terminal", "qrgen"):
    steps += [("call", lambda s, a=aid: s.launch(a)), ("wait", 0.35), shot(aid)]
steps += [("call", lambda s: s.go_home()), ("wait", 0.3), shot("home")]
sh.run(Script(steps, OUT))
print("shots:", n[0])
