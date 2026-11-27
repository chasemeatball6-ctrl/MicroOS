"""Wi-Fi management through NetworkManager (nmcli). Privileged changes go
through the helper; scanning and status are read-only nmcli calls."""
import re

from ..core import util, priv


def _split(line):
    # nmcli -t escapes ':' as '\:'
    return [p.replace("\\:", ":") for p in re.split(r"(?<!\\):", line)]


def status():
    """Return dict(enabled, ssid, device, ip, signal)."""
    d = {"enabled": None, "ssid": None, "device": None, "ip": None, "signal": None, "available": util.have("nmcli")}
    if not d["available"]:
        return d
    rc, out, _ = util.run(["nmcli", "-t", "radio", "wifi"], timeout=5)
    d["enabled"] = out.strip() == "enabled"
    rc, out, _ = util.run(["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL,DEVICE", "dev", "wifi"], timeout=8)
    for ln in out.splitlines():
        f = _split(ln)
        if len(f) >= 4 and f[0] == "yes":
            d["ssid"], d["signal"], d["device"] = f[1], int(f[2] or 0), f[3]
    if d["device"]:
        rc, out, _ = util.run(["nmcli", "-t", "-g", "IP4.ADDRESS", "dev", "show", d["device"]], timeout=5)
        d["ip"] = out.strip().split("/")[0] or None
    return d


def scan(rescan=True):
    if not util.have("nmcli"):
        return []
    rc, out, _ = util.run(["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list",
                           "--rescan", "yes" if rescan else "no"], timeout=25)
    nets = {}
    for ln in out.splitlines():
        f = _split(ln)
        if len(f) < 4 or not f[1]:
            continue
        ssid = f[1]
        sig = int(f[2] or 0)
        if ssid not in nets or nets[ssid]["signal"] < sig:
            nets[ssid] = {"ssid": ssid, "signal": sig, "security": f[3], "active": f[0] == "*"}
    return sorted(nets.values(), key=lambda n: (-n["active"], -n["signal"]))


def saved():
    rc, out, _ = util.run(["nmcli", "-t", "-f", "NAME,TYPE", "con", "show"], timeout=5)
    return [_split(l)[0] for l in out.splitlines() if l.endswith(":802-11-wireless")]


def connect(ssid, password=""):
    rc, out, err = priv.call("wifi-connect", ssid, timeout=45, input=password + "\n")
    return rc == 0, (out + err).strip()


def disconnect():
    rc, out, err = priv.call("wifi-disconnect")
    return rc == 0, (out + err).strip()


def forget(name):
    rc, out, err = priv.call("wifi-forget", name)
    return rc == 0, (out + err).strip()


def set_enabled(on):
    rc, out, err = priv.call("wifi-radio", "on" if on else "off")
    return rc == 0


def password(name):
    """Saved PSK (for QR Wi-Fi sharing)."""
    rc, out, err = priv.call("wifi-psk", name)
    return out.strip() if rc == 0 else None


def qr_payload(ssid, psk, security="WPA"):
    def esc(s):
        return re.sub(r'([\\;,:"])', r"\\\1", s or "")
    if not psk:
        return "WIFI:T:nopass;S:%s;;" % esc(ssid)
    return "WIFI:T:%s;S:%s;P:%s;;" % (security, esc(ssid), esc(psk))
