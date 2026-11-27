"""App tour screenshots: every app in several states, with sample content.

    python3 tests/shots_apps.py 1080x1920 /tmp/mos-shots/apps_portrait
    python3 tests/shots_apps.py 1920x1080 /tmp/mos-shots/apps_landscape

Sample content (photos, music, videos, notes, contacts, weather cache ...) is
generated locally. Wi-Fi and Bluetooth lists are SAMPLE DATA because the
build machine has no radios.
"""
import json
import os
import subprocess
import sys
import time
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MOS_CAMERA_TEST"] = "1"
from sim import make_shell, Script  # noqa

W, H = (int(v) for v in sys.argv[1].split("x"))
OUT = sys.argv[2]
sh, home = make_shell((W, H))
import pygame  # noqa
from microos.core import paths, util  # noqa
from microos.database import db  # noqa
from microos.store import catalog  # noqa
from microos.network import wifi, bt  # noqa

# ---------------------------------------------------------------- sample content
def seed_files():
    cam = paths.CAMERA_DIR
    os.makedirs(cam, exist_ok=True)
    palette = [((20, 60, 160), (250, 190, 40)), ((150, 40, 90), (255, 230, 240)), ((10, 110, 80), (220, 250, 120)),
               ((60, 30, 120), (120, 200, 255)), ((180, 80, 20), (255, 240, 200)), ((15, 15, 30), (90, 120, 255))]
    for i in range(12):
        a, b = palette[i % len(palette)]
        img = pygame.Surface((800, 600))
        for y in range(600):
            t = y / 599.0
            pygame.draw.line(img, tuple(int(a[k] * (1 - t) + b[k] * t * 0.6) for k in range(3)), (0, y), (799, y))
        pygame.draw.circle(img, b, (200 + i * 37 % 400, 300), 90 + i * 7 % 60)
        pygame.draw.polygon(img, (min(255, b[0] + 20), b[1], 255 - b[2] // 2), [(0, 600), (300 + i * 20, 380), (800, 600)])
        pygame.image.save(img, os.path.join(cam, "IMG_202611%02d_1%d0%02d0.jpg" % (10 + i, i % 6, i)))
    music = paths.USER_DIRS["Music"]
    for name in ("Midnight Drive", "Electric Dreams", "Purple Rain Walk", "Morning Coffee", "Pixel Sunset"):
        with wave.open(os.path.join(music, name + ".wav"), "w") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\0\0" * 8000)
    vids = paths.USER_DIRS["Videos"]
    for name, src in (("Holiday clip", "testsrc2"), ("Demo reel", "mandelbrot")):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "%s=size=640x360:rate=15" % src, "-t", "4",
                        "-pix_fmt", "yuv420p", os.path.join(vids, name + ".mp4")], check=False)
    docs = paths.USER_DIRS["Documents"]
    with open(os.path.join(docs, "shopping-list.txt"), "w") as f:
        f.write("Shopping list\n\n- Milk\n- Eggs\n- Bread\n- Coffee beans\n- Raspberry Pi Zero 2 W (spare)\n- microSD card 32 GB\n")
    with open(os.path.join(docs, "project-notes.md"), "w") as f:
        f.write("# MicroOS project\n\nIdeas:\n* weather station on the lock screen\n* photo frame mode\n* retro games\n")
    for n in ("report.pdf", "budget.csv", "slides.zip"):
        open(os.path.join(docs, n), "wb").write(os.urandom(20000))


def seed_db(s):
    now = time.time()
    for title, body, pin in (("Shopping", "Milk, eggs, bread, coffee", 1), ("Pi project ideas", "Weather station\nPhoto frame\nRetro console", 0),
                             ("Wi-Fi for guests", "Network: HomeGuest\nPassword on the fridge", 0), ("Books to read", "Dune\nThe Martian\nProject Hail Mary", 0)):
        db.x("INSERT INTO notes(title, body, pinned, updated) VALUES(?,?,?,?)", (title, body, pin, now))
    for name, phone, email, fav in (("Alex Morgan", "+44 7700 900123", "alex@example.com", 1), ("Sam Lee", "+44 7700 900456", "sam@example.com", 0),
                                    ("Jordan Kim", "+1 555 0100", "jordan@example.com", 1), ("Priya Shah", "+44 7700 900789", "priya@example.com", 0),
                                    ("Chris Taylor", "+1 555 0199", "chris@example.com", 0), ("Mum", "+44 7700 900000", "", 1)):
        db.x("INSERT INTO contacts(name, phone, email, favorite) VALUES(?,?,?,?)", (name, phone, email, fav))
    for d, t_, title in ((0, "09:30", "Stand-up"), (0, "14:00", "Dentist"), (2, "", "Birthday - Sam"), (5, "18:30", "Football"), (9, "10:00", "Pi meetup")):
        db.x("INSERT INTO events(day, time, title) VALUES(date('now', ?), ?, ?)", ("+%d day" % d, t_, title))
    db.x("INSERT INTO alarms(hhmm, label, days) VALUES('07:30', 'Wake up', '0,1,2,3,4')")
    db.x("INSERT INTO alarms(hhmm, label, days, enabled) VALUES('09:00', 'Weekend', '5,6', 0)")
    for txt in ("https://www.raspberrypi.com/documentation/", "MicroOS is awesome", "+44 7700 900123", "192.168.1.42"):
        db.x("INSERT INTO clipboard(text, ts) VALUES(?, ?)", (txt, now))
    dl = paths.USER_DIRS["Downloads"]
    for name, size in (("holiday-photos.zip", 48_000_000), ("song.mp3", 6_200_000), ("manual.pdf", 2_400_000)):
        open(os.path.join(dl, name), "wb").write(b"\0" * 1000)
        db.x("INSERT INTO downloads(url, path, size, status, ts) VALUES(?,?,?,?,?)",
             ("https://example.com/" + name, os.path.join(dl, name), size, "done", now - 3600))
    cache = {"city": "London", "ts": now, "desc": "Partly cloudy",
             "current": {"temperature": 14.2, "wind": 12.0, "humidity": 71},
             "daily": [{"day": time.strftime("%Y-%m-%d", time.localtime(now + i * 86400)), "max": 15 + i % 3, "min": 8 + i % 2,
                        "desc": ["Partly cloudy", "Light rain", "Clear", "Overcast", "Showers", "Clear", "Mostly clear"][i], "rain": [20, 70, 5, 30, 60, 0, 10][i]}
                       for i in range(7)]}
    os.makedirs(paths.CACHE_DIR, exist_ok=True)
    json.dump(cache, open(os.path.join(paths.CACHE_DIR, "weather.json"), "w"))
    s.settings.set("weather.city", "London")
    s.settings.set("weather.lat", 51.5)
    s.settings.set("weather.lon", -0.12)
    s.settings.set("update.server", "")
    s.settings.set("dev.enabled", True)
    for m in catalog.list_catalog():
        catalog.install_folder(m["_path"])
    s.reload_apps()


# SAMPLE DATA for radios (the build machine has no Wi-Fi / Bluetooth hardware)
wifi.status = lambda: {"enabled": True, "ssid": "HomeNetwork", "device": "wlan0", "ip": "192.168.1.42", "signal": 82, "available": True}
wifi.scan = lambda rescan=True: [{"ssid": "HomeNetwork", "signal": 82, "security": "WPA2", "active": True},
                                 {"ssid": "HomeGuest", "signal": 74, "security": "WPA2", "active": False},
                                 {"ssid": "CoffeeShop Free", "signal": 51, "security": "", "active": False},
                                 {"ssid": "Neighbour-5G-24", "signal": 38, "security": "WPA3", "active": False},
                                 {"ssid": "Printer-DIRECT", "signal": 22, "security": "WPA2", "active": False}]
wifi.saved = lambda: ["HomeNetwork", "HomeGuest"]
import microos.applications.wifi as wifiapp  # noqa
wifiapp.util.have = lambda c: True
import microos.hardware.info as hwinfo  # noqa
hwinfo.wifi_present = lambda: True
hwinfo.bluetooth_present = lambda: True
bt.available = lambda: True
bt.powered = lambda: True
bt.devices = lambda kind=None: [{"mac": "AA:BB:CC:11:22:33", "name": "Logitech K380 Keyboard"}, {"mac": "AA:BB:CC:44:55:66", "name": "JBL Go Speaker"}]
bt.info = lambda mac: {"paired": True, "connected": mac.endswith("33"), "trusted": True, "icon": ""}
bt.scan = lambda seconds=8: bt.devices() + [{"mac": "DE:AD:BE:EF:00:01", "name": "Xbox Wireless Controller"}]

seed_files()

n = [0]


def shot(name):
    n[0] += 1
    return ("shot", "%03d_%s" % (n[0], name))


def L(aid, intent=None):
    return ("call", lambda s: s.launch(aid, intent))


def A(aid, fn):
    return ("call", lambda s: fn(s.apps[aid]))


def wait(t=0.3):
    return ("wait", t)


steps = [("until", lambda s: s.mode == "lock", 10), ("call", seed_db), ("call", lambda s: s.unlock()), wait()]
S = steps.append


def add(*xs):
    steps.extend(xs)


# Camera
add(L("camera"), ("until", lambda s: s.apps["camera"].stream and s.apps["camera"].stream.frame, 15), wait(0.4), shot("camera_photo"),
    A("camera", lambda a: setattr(a, "mode", "video")), wait(), shot("camera_video"),
    A("camera", lambda a: a._settings_dialog()), wait(), shot("camera_settings"), ("call", lambda s: s.dialogs.clear()))
# Gallery
add(L("gallery"), wait(1.5), shot("gallery_grid"), A("gallery", lambda a: a._show(2)), wait(1.0), shot("gallery_viewer"),
    A("gallery", lambda a: setattr(a, "zoom", 2.2)), wait(0.4), shot("gallery_zoomed"), A("gallery", lambda a: setattr(a, "view", None)))
# Files
add(L("files"), wait(1.0), shot("files_locations"), A("files", lambda a: a.go(paths.CAMERA_DIR)), A("files", lambda a: setattr(a, "grid", True)),
    wait(0.8), shot("files_photos_grid"), A("files", lambda a: (a.go(paths.USER_DIRS["Documents"]), setattr(a, "grid", False))), wait(0.4),
    shot("files_documents_list"))
# Settings
add(L("settings"), A("settings", lambda a: (setattr(a, "cat", None) if W < H else setattr(a, "cat", "appearance"))), wait(), shot("settings_main"),
    A("settings", lambda a: setattr(a, "cat", "display")), wait(), shot("settings_display"),
    A("settings", lambda a: setattr(a, "cat", "about")), wait(), shot("settings_about"))
# Browser
add(L("browser"), wait(), shot("browser_start"))
# Notes
add(L("notes"), wait(), shot("notes_list"), A("notes", lambda a: a._load(2)), wait(), shot("notes_editor"))
# Calculator
add(L("calculator"), A("calculator", lambda a: [a.press(k) for k in ["(", "1", "2", "+", "3", "0", ")", "×", "4"]]), wait(), shot("calculator"),
    A("calculator", lambda a: a.press("=")), wait(), shot("calculator_result"))
# Clock
for tab in ("alarm", "world", "timer", "stopwatch"):
    add(L("clock"), A("clock", lambda a, tab=tab: setattr(a, "tab", tab)), wait(), shot("clock_" + tab))
# Calendar, Contacts
add(L("calendar"), wait(), shot("calendar"), L("contacts"), wait(), shot("contacts_list"),
    A("contacts", lambda a: setattr(a, "cur", 1)), wait(), shot("contacts_detail"), A("contacts", lambda a: setattr(a, "cur", None)))
# Music, Video
add(L("music"), wait(1.0), A("music", lambda a: (setattr(a, "idx", 1), setattr(a, "mixer_ok", False))), wait(), shot("music"))
add(L("video"), wait(1.0), shot("video_library"),
    A("video", lambda a: (setattr(a, "current", os.path.join(paths.USER_DIRS["Videos"], "Holiday clip.mp4")), setattr(a, "audio", False), a._start(0.0))),
    wait(2.5), ("call", lambda s: setattr(s.apps["video"], "controls_until", time.monotonic() + 5)), wait(0.3), shot("video_player"),
    ("call", lambda s: s.close_app("video")))
# Terminal
add(L("terminal"), wait(0.8), A("terminal", lambda a: a.write("echo Hello from MicroOS; uname -m; ls ~\r")), wait(1.2), shot("terminal"))
# QR
add(L("qrscanner"), ("until", lambda s: s.apps["qrscanner"].stream and s.apps["qrscanner"].stream.frame, 15), wait(0.4), shot("qr_scanner"),
    ("call", lambda s: s.close_app("qrscanner")),
    L("qrgen"), A("qrgen", lambda a: setattr(a, "text", "https://www.raspberrypi.com")), wait(0.5), shot("qr_generator"),
    A("qrgen", lambda a: (setattr(a, "mode", "wifi"), setattr(a, "ssid", "HomeGuest"), setattr(a, "pw", "welcome123"))), wait(0.5), shot("qr_wifi"))
# Wi-Fi, Bluetooth (sample data)
add(L("wifi"), wait(1.0), shot("wifi_sample_networks"))
add(L("bluetooth"), wait(0.8), A("bluetooth", lambda a: setattr(a, "scan_task", util.Task(bt.scan))), wait(0.8), shot("bluetooth_sample_devices"))
# Storage, System Monitor
add(L("storage"), wait(1.5), shot("storage"), L("sysmon"), wait(2.3), shot("sysmon_overview"),
    A("sysmon", lambda a: (setattr(a, "tab", "processes"), setattr(a, "last", 0))), wait(2.3), shot("sysmon_processes"),
    A("sysmon", lambda a: setattr(a, "tab", "services")), wait(1.0), shot("sysmon_services"))
# Downloads, Text editor
add(L("downloads"), wait(), shot("downloads"),
    L("texteditor", {"open": os.path.join(paths.USER_DIRS["Documents"], "shopping-list.txt")}), wait(), shot("text_editor"))
# Weather, Screenshot, Clipboard
add(L("weather"), wait(), shot("weather"), L("screenshot"), wait(), shot("screenshot_app"), L("clipboard"), wait(), shot("clipboard"))
# App Manager
add(L("appmanager"), wait(), shot("appmanager_apps"), A("appmanager", lambda a: setattr(a, "sel", "camera")), wait(), shot("appmanager_camera_info"),
    A("appmanager", lambda a: (setattr(a, "sel", None), setattr(a, "tab", "running"))), wait(), shot("appmanager_running"),
    A("appmanager", lambda a: setattr(a, "tab", "linux")), wait(), shot("appmanager_linux_packages"))
# Store
add(L("store"), wait(), shot("store_discover"), A("store", lambda a: setattr(a, "tab", "installed")), wait(), shot("store_installed"),
    A("store", lambda a: (setattr(a, "tab", "discover"), setattr(a, "detail", next(m for m in a.cat if m["id"] == "cast")))), wait(),
    shot("store_screen_cast"), A("store", lambda a: setattr(a, "detail", None)))
# Updates, Backup, Recovery
add(L("updates"), wait(), shot("update_center"), L("backup"), wait(), A("backup", lambda a: a._create(False, None)), wait(2.0),
    shot("backup"), L("recovery"), wait(), shot("recovery"),
    A("recovery", lambda a: a.run_diag("Memory", __import__("microos.recovery.tools", fromlist=["x"]).memory_report)), wait(1.0), shot("recovery_memory_report"),
    A("recovery", lambda a: a.back()))
# File sharing, Device info
add(L("filesharing"), ("call", lambda s: __import__("microos.applications.filesharing_server", fromlist=["x"]).start(s)), wait(0.6),
    shot("file_sharing_on"), ("call", lambda s: __import__("microos.applications.filesharing_server", fromlist=["x"]).stop(s)),
    L("deviceinfo"), wait(1.0), shot("device_info"))
# Store apps
add(L("cast"), wait(0.6), shot("screen_cast"))


def sketch(a):
    import math
    a.canvas = None
    s = sh
    s.frame(None)
    c = a.canvas
    w, h = c.get_size()
    pts = [(int(w * (0.1 + 0.8 * i / 60)), int(h * (0.5 + 0.3 * math.sin(i / 6.0)))) for i in range(61)]
    pygame.draw.lines(c, (47, 123, 255), False, pts, 10)
    pygame.draw.circle(c, (250, 204, 21), (int(w * 0.75), int(h * 0.28)), int(min(w, h) * 0.12))
    pygame.draw.rect(c, (139, 92, 246), (int(w * 0.12), int(h * 0.12), int(w * 0.25), int(h * 0.22)), 8, border_radius=20)
    pygame.draw.line(c, (34, 197, 94), (int(w * 0.15), int(h * 0.9)), (int(w * 0.85), int(h * 0.82)), 14)


add(L("sketchpad"), wait(), A("sketchpad", sketch), wait(), shot("sketchpad"),
    L("converter"), A("converter", lambda a: (setattr(a, "cat", "Temperature"), setattr(a, "a", "°C"), setattr(a, "b", "°F"), setattr(a, "value", "21"))),
    wait(), shot("unit_converter"),
    L("snake"), A("snake", lambda a: setattr(a, "state", "playing")), wait(2.5), shot("snake"))
add(("call", lambda s: s.go_home()), wait(0.4), shot("home"))

sh.run(Script(steps, OUT))
print("shots:", n[0])
