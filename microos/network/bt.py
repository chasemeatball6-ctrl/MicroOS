"""Bluetooth through BlueZ's bluetoothctl (user `mos` is in group bluetooth)."""
import re

from ..core import util


def _ctl(*args, timeout=10):
    return util.run(["bluetoothctl"] + list(args), timeout=timeout)


def available():
    return util.have("bluetoothctl")


def powered():
    rc, out, _ = _ctl("show", timeout=5)
    if rc != 0 or "No default controller" in out:
        return None
    return "Powered: yes" in out


def set_power(on):
    if on:
        util.run(["rfkill", "unblock", "bluetooth"], timeout=5)
    rc, out, err = _ctl("power", "on" if on else "off")
    return rc == 0 and "succeeded" in (out + err)


def devices(kind=None):
    args = ["devices"] + ([kind] if kind else [])
    rc, out, _ = _ctl(*args, timeout=5)
    res = []
    for ln in out.splitlines():
        m = re.match(r"Device ([0-9A-F:]{17}) (.*)", ln.strip())
        if m:
            res.append({"mac": m.group(1), "name": m.group(2)})
    return res


def info(mac):
    rc, out, _ = _ctl("info", mac, timeout=5)
    return {"paired": "Paired: yes" in out, "connected": "Connected: yes" in out,
            "trusted": "Trusted: yes" in out, "icon": (re.search(r"Icon: (\S+)", out) or [None, ""])[1]}


def scan(seconds=8):
    _ctl("--timeout", str(seconds), "scan", "on", timeout=seconds + 5)
    return devices()


def pair(mac):
    rc, out, err = _ctl("--timeout", "20", "pair", mac, timeout=30)
    ok = "Pairing successful" in out or "AlreadyExists" in (out + err)
    if ok:
        _ctl("trust", mac)
        _ctl("--timeout", "10", "connect", mac, timeout=15)
    return ok, (out + err).strip().splitlines()[-1:] or [""]


def connect(mac):
    rc, out, err = _ctl("--timeout", "10", "connect", mac, timeout=15)
    return "Connection successful" in out


def disconnect(mac):
    rc, out, err = _ctl("disconnect", mac)
    return rc == 0


def remove(mac):
    rc, out, err = _ctl("remove", mac)
    return rc == 0
