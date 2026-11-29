"""Catalogue of native MicroOS applications (Part 10 / Part 15).

Modules are imported only when an app is launched.  Third-party native apps
(.mosapp packages installed by App Manager) are discovered in
~/.local/share/microos/apps/<id>/manifest.json.
"""
import json
import os

from ..core import paths


class AppInfo:
    def __init__(self, id, name, glyph, module, category, desc, needs=(), system=True, path=None, version="1.0"):
        self.id, self.name, self.glyph, self.module = id, name, glyph, module
        self.category, self.desc, self.needs = category, desc, tuple(needs)
        self.system, self.path, self.version = system, path, version

    def __repr__(self):
        return "<App %s>" % self.id


A = AppInfo
BUILTIN = [
    A("camera", "Camera", "camera", "microos.applications.camera", "Media", "Take photos and videos with a USB webcam.", ["camera"]),
    A("gallery", "Gallery", "gallery", "microos.applications.gallery", "Media", "Browse photos and screenshots."),
    A("files", "Files", "folder", "microos.applications.files", "Tools", "Manage files, folders and USB drives."),
    A("settings", "Settings", "gear", "microos.settings.app", "System", "Configure MicroOS."),
    A("web", "Web", "globe", "microos.applications.web", "Internet",
      "Full web browser (Chromium). MicroOS closes everything else while it is open, for speed.", ["internet"]),
    A("browser", "Lite Browser", "globe_s", "microos.applications.browser", "Internet",
      "Lightweight text-mode web reader. Needs internet.", ["internet"]),
    A("notes", "Notes", "note", "microos.applications.notes", "Productivity", "Offline notes."),
    A("calculator", "Calculator", "calc", "microos.applications.calculator", "Tools", "Standard and scientific calculator."),
    A("clock", "Clock", "clock", "microos.applications.clock", "Tools", "Alarms, timer, stopwatch and world clock."),
    A("calendar", "Calendar", "calendar", "microos.applications.calendar", "Productivity", "Month view with events."),
    A("music", "Music", "music", "microos.applications.music", "Media", "Play MP3, OGG, FLAC and WAV files.", ["audio"]),
    A("video", "Video", "video", "microos.applications.video", "Media", "Play video files (decoded with ffmpeg)."),
    A("terminal", "Terminal", "terminal", "microos.applications.terminal", "System", "Linux shell."),
    A("qrscanner", "QR Scanner", "qr_scan", "microos.applications.qrscanner", "Tools", "Scan QR codes with the camera.", ["camera"]),
    A("qrgen", "QR Generator", "qr", "microos.applications.qrgen", "Tools", "Create QR codes for text, links and Wi-Fi."),
    A("wifi", "Wi-Fi", "wifi", "microos.applications.wifi", "Connectivity", "Find and join Wi-Fi networks."),
    A("bluetooth", "Bluetooth", "bluetooth", "microos.applications.bluetooth", "Connectivity", "Pair Bluetooth devices."),
    A("storage", "Storage", "storage", "microos.applications.storage", "System", "SD card and USB storage usage."),
    A("sysmon", "System Monitor", "monitor", "microos.applications.sysmon", "System", "CPU, memory, temperature and processes."),
    A("downloads", "Downloads", "download", "microos.applications.downloads", "Internet", "Download files from the web.", ["internet"]),
    A("texteditor", "Text Editor", "texteditor", "microos.applications.texteditor", "Productivity", "Edit plain text files."),
    A("contacts", "Contacts", "contacts", "microos.applications.contacts", "Productivity", "Address book."),
    A("weather", "Weather", "weather", "microos.applications.weather", "Internet",
      "Forecast from open-meteo.com. Needs internet.", ["internet"]),
    A("screenshot", "Screenshot", "screenshot", "microos.applications.screenshot", "Tools", "Screenshots and screen recording."),
    A("store", "App Store", "store", "microos.applications.store", "System",
      "Install apps from the MicroOS catalog or from .mosapp files."),
    A("appmanager", "App Manager", "appmanager", "microos.applications.appmanager", "System", "Installed apps, permissions and packages."),
    A("updates", "Update Center", "update", "microos.applications.updates", "System", "Check for and install MicroOS updates."),
    A("backup", "Backup", "backup", "microos.applications.backup", "System", "Back up and restore your data and settings."),
    A("recovery", "Recovery", "recovery", "microos.applications.recovery", "System", "Diagnostics, repair and reset tools."),
    A("filesharing", "File Sharing", "filesharing", "microos.applications.filesharing", "Connectivity",
      "Share files with devices on your network."),
    A("clipboard", "Clipboard", "clipboard", "microos.applications.clipboard", "Tools", "Clipboard history."),
    A("deviceinfo", "Device Info", "deviceinfo", "microos.applications.deviceinfo", "System", "Hardware and software information."),
]

CATEGORIES = ["All", "Media", "Productivity", "Tools", "Internet", "Connectivity", "System"]


def user_apps_dir():
    return os.path.join(paths.DATA_DIR, "apps")


def discover():
    apps = list(BUILTIN)
    d = user_apps_dir()
    if os.path.isdir(d):
        for name in sorted(os.listdir(d)):
            mf = os.path.join(d, name, "manifest.json")
            try:
                with open(mf) as f:
                    m = json.load(f)
                apps.append(AppInfo(m["id"], m["name"], m.get("glyph", "apps"), m.get("module", "main"),
                                    m.get("category", "Tools"), m.get("description", ""), m.get("needs", []),
                                    system=False, path=os.path.join(d, name), version=m.get("version", "1.0")))
            except (OSError, ValueError, KeyError):
                continue
    return apps
