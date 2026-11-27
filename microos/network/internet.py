"""Internet connection status and an on-demand connection test.

MicroOS never contacts the internet on its own; the test only runs when the
user presses "Test internet".  It checks, step by step: a network link
(Wi-Fi or Ethernet), an IP address, a default gateway, DNS name lookup and an
HTTPS connection, so the result says *where* a problem is.
"""
import socket
import ssl
import time

from ..core import util
from ..hardware import info

TEST_HOST = "www.raspberrypi.com"


def links():
    """[(device, type, state, connection)] from NetworkManager, or sysfs as a fallback."""
    out = []
    rc, txt, _ = util.run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device"], timeout=6)
    if rc == 0:
        for ln in txt.splitlines():
            p = ln.split(":")
            if len(p) >= 4 and p[1] in ("wifi", "ethernet"):
                out.append((p[0], p[1], p[2], p[3]))
        return out
    import os
    for dev in sorted(os.listdir("/sys/class/net")) if os.path.isdir("/sys/class/net") else []:
        if dev == "lo":
            continue
        typ = "wifi" if os.path.isdir("/sys/class/net/%s/wireless" % dev) else "ethernet"
        st = util.read_file("/sys/class/net/%s/operstate" % dev, "unknown")
        out.append((dev, typ, "connected" if st == "up" else st, ""))
    return out


def gateway():
    rc, out, _ = util.run(["ip", "route", "show", "default"], timeout=3)
    parts = out.split()
    return parts[2] if len(parts) > 2 and parts[0] == "default" else None


def status():
    """Quick, offline status (no network traffic)."""
    ls = links()
    connected = [l for l in ls if l[2].startswith("connected") and "disconnected" not in l[2]]
    return {"links": ls, "connected": connected, "ips": info.ip_addresses(), "gateway": gateway()}


def test():
    """Run the step-by-step connection test. Returns (ok, [(step, ok, detail)])."""
    steps = []
    st = status()
    if not st["connected"]:
        steps.append(("Network link", False, "Not connected to Wi-Fi or Ethernet"))
        return False, steps
    steps.append(("Network link", True, ", ".join("%s (%s)" % (c[3] or c[0], c[1]) for c in st["connected"])))
    if not st["ips"]:
        steps.append(("IP address", False, "No address from the router (DHCP)"))
        return False, steps
    steps.append(("IP address", True, ", ".join(ip for _, ip in st["ips"])))
    if not st["gateway"]:
        steps.append(("Router", False, "No default gateway"))
        return False, steps
    steps.append(("Router", True, st["gateway"]))
    t0 = time.monotonic()
    try:
        socket.setdefaulttimeout(6)
        addr = socket.getaddrinfo(TEST_HOST, 443, proto=socket.IPPROTO_TCP)[0][4][0]
        steps.append(("Name lookup (DNS)", True, "%s → %s" % (TEST_HOST, addr)))
    except OSError as e:
        steps.append(("Name lookup (DNS)", False, "DNS is not working (%s)" % e))
        return False, steps
    try:
        t0 = time.monotonic()
        ctx = ssl.create_default_context()
        with socket.create_connection((TEST_HOST, 443), timeout=8) as sock:
            with ctx.wrap_socket(sock, server_hostname=TEST_HOST):
                pass
        ms = (time.monotonic() - t0) * 1000
        steps.append(("Secure web connection", True, "%d ms" % ms))
    except ssl.SSLError as e:
        steps.append(("Secure web connection", False, "Certificate problem - is the date/time correct? (%s)" % e.reason))
        return False, steps
    except OSError as e:
        steps.append(("Secure web connection", False, "Blocked or unreachable (%s)" % e))
        return False, steps
    return True, steps
