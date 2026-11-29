"""Cheap hardware/system readings from /proc and /sys (no polling daemons)."""
import glob
import os
import platform
import socket
import time

from ..core import util


def model():
    m = util.read_file("/proc/device-tree/model", "").replace("\x00", "")
    return m or platform.machine()


def cpu_temp():
    t = util.read_file("/sys/class/thermal/thermal_zone0/temp", "")
    return int(t) / 1000.0 if t.lstrip("-").isdigit() else None


def cpu_freq():
    f = util.read_file("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq", "")
    return int(f) // 1000 if f.isdigit() else None


def governor():
    return util.read_file("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor", "n/a")


def throttled():
    """Raspberry Pi under-voltage/throttle flags via vcgencmd (if present)."""
    rc, out, _ = util.run(["vcgencmd", "get_throttled"], timeout=2)
    if rc == 0 and "=" in out:
        try:
            return int(out.strip().split("=")[1], 16)
        except ValueError:
            pass
    return None


class CPU:
    def __init__(self):
        self.prev = None

    def usage(self):
        line = util.read_file("/proc/stat", "").split("\n")[0].split()
        if len(line) < 5:
            return 0.0
        vals = [int(v) for v in line[1:]]
        idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
        total = sum(vals)
        if self.prev is None:
            self.prev = (idle, total)
            return 0.0
        di, dt = idle - self.prev[0], total - self.prev[1]
        self.prev = (idle, total)
        return 100.0 * (1 - di / dt) if dt > 0 else 0.0


def meminfo():
    d = {}
    for ln in util.read_file("/proc/meminfo", "").split("\n"):
        parts = ln.split()
        if len(parts) >= 2:
            d[parts[0].rstrip(":")] = int(parts[1]) * 1024
    total = d.get("MemTotal", 0)
    avail = d.get("MemAvailable", d.get("MemFree", 0))
    return {"total": total, "available": avail, "used": total - avail,
            "swap_total": d.get("SwapTotal", 0), "swap_free": d.get("SwapFree", 0)}


def own_rss():
    for ln in util.read_file("/proc/self/status", "").split("\n"):
        if ln.startswith("VmRSS:"):
            return int(ln.split()[1]) * 1024
    return 0


def uptime():
    u = util.read_file("/proc/uptime", "0").split()
    return float(u[0]) if u else 0.0


def loadavg():
    return util.read_file("/proc/loadavg", "0 0 0").split()[:3]


def hostname():
    return socket.gethostname()


def ip_addresses():
    """Non-loopback IPv4 addresses (no external commands)."""
    out = []
    rc, txt, _ = util.run(["ip", "-4", "-o", "addr", "show"], timeout=2)
    for ln in txt.split("\n"):
        parts = ln.split()
        if len(parts) >= 4 and parts[1] != "lo":
            out.append((parts[1], parts[3].split("/")[0]))
    return out


def kernel():
    return platform.release()


def os_release():
    d = {}
    for ln in util.read_file("/etc/os-release", "").split("\n"):
        if "=" in ln:
            k, v = ln.split("=", 1)
            d[k] = v.strip('"')
    return d.get("PRETTY_NAME", platform.platform())


def cameras():
    """List V4L2 capture devices: [(dev, name)]."""
    res = []
    for p in sorted(glob.glob("/sys/class/video4linux/video*")):
        dev = "/dev/" + os.path.basename(p)
        name = util.read_file(p + "/name", os.path.basename(p))
        idx = util.read_file(p + "/index", "0")
        # USB webcams expose metadata nodes with index 1; keep index 0 nodes from USB devices
        devpath = os.path.realpath(p + "/device")
        if idx != "0":
            continue
        if "usb" not in devpath and "bcm2835" in name.lower():
            continue  # ISP / codec nodes of the Pi itself
        # raw CSI receiver nodes (ribbon cameras) only give Bayer data: those cameras are used
        # through libcamera/rpicam instead (see microos.camera.capture, ids "csi:N")
        if any(k in name.lower() for k in ("codec", "isp", "unicam", "rpivid", "hevc", "rp1-cfe", "pispbe")):
            continue
        res.append((dev, name))
    return res


def usb_devices():
    res = []
    for p in glob.glob("/sys/bus/usb/devices/*"):
        prod = util.read_file(p + "/product", "")
        if prod and util.read_file(p + "/bDeviceClass", "") != "09":
            res.append((prod, util.read_file(p + "/manufacturer", ""), util.read_file(p + "/idVendor", ""),
                        util.read_file(p + "/idProduct", "")))
    return res


def wifi_signal():
    """(iface, quality 0-100) from /proc/net/wireless - no subprocess."""
    lines = util.read_file("/proc/net/wireless", "").split("\n")[2:]
    for ln in lines:
        parts = ln.split()
        if len(parts) >= 3:
            try:
                q = float(parts[2].rstrip("."))
                return parts[0].rstrip(":"), int(min(100, q * 100 / 70))
            except ValueError:
                pass
    return None


def net_state(iface="wlan0"):
    return util.read_file("/sys/class/net/%s/operstate" % iface, "absent")


def net_bytes():
    rx = tx = 0
    for ln in util.read_file("/proc/net/dev", "").split("\n")[2:]:
        if ":" in ln:
            name, data = ln.split(":", 1)
            if name.strip() == "lo":
                continue
            f = data.split()
            rx += int(f[0])
            tx += int(f[8])
    return rx, tx


def processes():
    res = []
    pagesize = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % pid) as f:
                st = f.read()
            name = st[st.index("(") + 1:st.rindex(")")]
            rest = st[st.rindex(")") + 2:].split()
            utime, stime = int(rest[11]), int(rest[12])
            rss = int(rest[21]) * pagesize
            with open("/proc/%s/status" % pid) as f:
                uid = next((ln.split()[1] for ln in f if ln.startswith("Uid:")), "0")
            res.append({"pid": int(pid), "name": name, "cpu": utime + stime, "rss": rss, "uid": int(uid)})
        except (OSError, ValueError, IndexError):
            continue
    return res


def bluetooth_present():
    return bool(glob.glob("/sys/class/bluetooth/hci*"))


def wifi_present():
    return os.path.isdir("/sys/class/net/wlan0") or bool(glob.glob("/sys/class/net/wl*"))


def now():
    return time.time()
