"""Recovery, repair and diagnostics (Part 17).  Used by the Recovery app,
the graphical recovery mode and the text-mode (keyboard only) recovery."""
import glob
import json
import os
import shutil
import sqlite3

from ..core import paths, util, priv
from ..core.config import Settings, DEFAULTS
from ..hardware import info
from ..storage import storage


def repair_config():
    """Validate settings, home layout and database; quarantine anything damaged."""
    report = []
    for name in ("settings.json", "home.json"):
        p = os.path.join(paths.CONFIG_DIR, name)
        if not os.path.exists(p):
            report.append("%s: missing (defaults will be used)" % name)
            continue
        try:
            with open(p) as f:
                d = json.load(f)
            if not isinstance(d, dict):
                raise ValueError("wrong type")
            if name == "settings.json":
                bad = [k for k, v in d.items() if k in DEFAULTS and DEFAULTS[k] is not None and v is not None
                       and type(v) is not type(DEFAULTS[k]) and not (isinstance(v, (int, float)) and isinstance(DEFAULTS[k], (int, float)))]
                for k in bad:
                    del d[k]
                if bad:
                    with open(p, "w") as f:
                        json.dump(d, f, indent=1)
                    report.append("settings.json: reset %d invalid values (%s)" % (len(bad), ", ".join(bad[:5])))
                else:
                    report.append("settings.json: OK")
            else:
                report.append("%s: OK" % name)
        except (OSError, ValueError) as e:
            os.replace(p, p + ".corrupt")
            report.append("%s: damaged (%s) - moved aside, defaults restored" % (name, e))
    dbp = os.path.join(paths.DATA_DIR, "mos.db")
    if os.path.exists(dbp):
        try:
            c = sqlite3.connect(dbp)
            r = c.execute("PRAGMA integrity_check").fetchone()[0]
            c.close()
            report.append("database: %s" % r)
            if r != "ok":
                shutil.copy2(dbp, dbp + ".damaged")
        except sqlite3.Error as e:
            report.append("database: error %s" % e)
    n = storage.clear_cache()
    report.append("caches cleared (%s)" % util.human_size(n))
    return "\n".join(report)


def reset_interface():
    s = Settings()
    for p in ("theme.", "anim.", "display.scale", "statusbar.", "nav.", "keyboard.", "mouse.", "touch."):
        s.reset(p)
    try:
        os.remove(os.path.join(paths.CONFIG_DIR, "home.json"))
    except OSError:
        pass
    return "Interface settings, touch calibration and home layout reset to defaults."


def reset_theme():
    s = Settings()
    s.reset("theme.")
    s.reset("anim.")
    return "Default theme restored."


def reset_all_settings():
    s = Settings()
    s.reset("")
    return "All MicroOS settings restored to defaults (files kept)."


def logs(lines=200):
    rc, out, err = util.run(["journalctl", "-b", "--no-pager", "-n", str(lines), "-o", "short"], timeout=15)
    if rc != 0 or not out.strip():
        out = util.read_file(os.path.join(paths.DATA_DIR, "microos.log"), "") or err or "No logs available."
    return out


def startup_report():
    out = []
    st = paths.STATE_DIR
    out.append("Boot failure counter: %s" % util.read_file(os.path.join(st, "ui-failures"), "0"))
    pend = util.read_file(os.path.join(st, "update-pending.json"), "")
    if pend:
        out.append("Pending update: %s" % pend)
    last = util.read_file(os.path.join(st, "last-failure.log"), "")
    if last:
        out.append("Last interface failure:\n" + last[-1500:])
    rc, o, _ = util.run(["journalctl", "-u", "microos", "-b", "--no-pager", "-n", "40", "-p", "warning"], timeout=10)
    if o.strip():
        out.append("Interface warnings this boot:\n" + o[-2000:])
    rc, o, _ = util.run(["systemctl", "--failed", "--no-legend", "--plain"], timeout=10)
    out.append("Failed services: " + (o.strip() or "none"))
    return "\n\n".join(out)


def disk_report():
    out = []
    for mp in ("/", paths.BOOT_DIR):
        u = storage.usage(mp)
        if u["total"]:
            out.append("%s: %s free of %s" % (mp, util.human_size(u["free"]), util.human_size(u["total"])))
    for name, size in storage.category_sizes().items():
        out.append("  %s: %s" % (name, util.human_size(size)))
    return "\n".join(out)


def memory_report():
    m = info.meminfo()
    out = ["Total %s, available %s, swap used %s of %s" % (util.human_size(m["total"]), util.human_size(m["available"]),
                                                            util.human_size(m["swap_total"] - m["swap_free"]), util.human_size(m["swap_total"]))]
    procs = sorted(info.processes(), key=lambda p: -p["rss"])[:8]
    out += ["  %-18s %8s" % (p["name"][:18], util.human_size(p["rss"])) for p in procs]
    return "\n".join(out)


def display_report():
    out = []
    for d in sorted(glob.glob("/sys/class/graphics/fb*")):
        out.append("%s: %s %s bpp, driver %s" % (os.path.basename(d), util.read_file(d + "/virtual_size"),
                                                 util.read_file(d + "/bits_per_pixel"), util.read_file(d + "/name")))
    for c in sorted(glob.glob("/sys/class/drm/card*-*")):
        out.append("%s: %s" % (os.path.basename(c), util.read_file(c + "/status")))
    bl = glob.glob("/sys/class/backlight/*")
    out.append("Backlight: %s" % (", ".join(os.path.basename(b) for b in bl) or "none"))
    return "\n".join(out) or "No framebuffer found."


def usb_report():
    devs = info.usb_devices()
    out = ["%s %s [%s:%s]" % (m, p, v, i) for p, m, v, i in devs] or ["No USB devices."]
    for p in storage.usb_partitions():
        out.append("storage %s %s %s mounted at %s" % (p["name"], p["fstype"], util.human_size(p["size"]), p["mount"]))
    return "\n".join(out)


def camera_report():
    cams = info.cameras()
    if not cams:
        return "No V4L2 camera found. Check the USB OTG adapter and try another USB port/cable."
    out = []
    for dev, name in cams:
        out.append("%s: %s" % (dev, name))
        rc, o, _ = util.run(["v4l2-ctl", "-d", dev, "--list-formats-ext"], timeout=5)
        out.append(o[:1200])
    return "\n".join(out)


def input_report(shell=None):
    ev = getattr(getattr(shell, "input", None), "evdev", None)
    if ev:
        return "\n".join("%s: %s (%s)" % (p, n, ", ".join(k)) for n, k, p in ev.describe()) or "No input devices."
    out = []
    for p in sorted(glob.glob("/sys/class/input/event*")):
        out.append("%s: %s" % (os.path.basename(p), util.read_file(p + "/device/name")))
    return "\n".join(out) or "No input devices."


def network_report():
    out = []
    for iface, ip in info.ip_addresses():
        out.append("%s %s" % (iface, ip))
    rc, o, _ = util.run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "dev"], timeout=8)
    out.append(o.strip() or "nmcli unavailable")
    rc, o, _ = util.run(["ip", "route", "show", "default"], timeout=3)
    gw = o.split()[2] if o.startswith("default") and len(o.split()) > 2 else None
    if gw:
        rc, o, _ = util.run(["ping", "-c", "2", "-W", "2", gw], timeout=8)
        out.append("Gateway %s: %s" % (gw, "reachable" if rc == 0 else "NOT reachable"))
    else:
        out.append("No default gateway (not connected)")
    import socket
    try:
        socket.setdefaulttimeout(4)
        socket.gethostbyname("raspberrypi.com")
        out.append("DNS: working")
    except OSError:
        out.append("DNS: not working")
    return "\n".join(out)


def schedule_fsck():
    rc, out, err = priv.call("fsck-next-boot")
    return "The SD card will be checked on the next boot." if rc == 0 else "Could not schedule check: %s" % (err or out)


def reinstall_factory():
    """Switch the application layer back to the factory version shipped in the image."""
    rc, out, err = priv.call("reinstall-factory")
    return rc == 0, (out or err).strip()
