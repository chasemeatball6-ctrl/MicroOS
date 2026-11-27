"""Local network file sharing + remote monitoring web server (Part 19).

A small threaded HTTP server (Python standard library) serving the user's
home folders with directory listing, downloads, uploads into Downloads,
and a /status page / JSON for remote system monitoring.  Runs inside the
MicroOS process only while enabled; protected by a random access PIN shown
on screen.  LAN only, plain HTTP: do not enable on untrusted networks.
"""
import html
import json
import os
import secrets
import shutil
import threading
import time
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

from .. import VERSION_NAME
from ..core import paths, util, log
from ..hardware import info

L = log.get("share")
_server = None
_thread = None
STATE = {"pin": None, "port": None, "requests": 0, "started": None}

ROOTS = {"downloads": "Downloads", "pictures": "Pictures", "videos": "Videos", "music": "Music", "documents": "Documents"}
CSS = ("body{font-family:sans-serif;background:#0b0b10;color:#eef;margin:0;padding:16px;max-width:900px}"
       "a{color:#5b9bff;text-decoration:none}li{padding:6px 0;border-bottom:1px solid #223}ul{list-style:none;padding:0}"
       "h1{font-size:20px}.b{background:#2f7bff;color:#fff;border:0;padding:8px 14px;border-radius:8px}"
       "small{color:#99a}")


class Handler(BaseHTTPRequestHandler):
    server_version = "MicroOS-FileSharing/1.0"

    def log_message(self, fmt, *args):
        L.info("%s %s", self.client_address[0], fmt % args)

    def _authed(self):
        q = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(q.query)
        cookie = self.headers.get("Cookie", "")
        if params.get("pin", [""])[0] == STATE["pin"] or ("mospin=%s" % STATE["pin"]) in cookie:
            return True
        return False

    def _send(self, code, body, ctype="text/html; charset=utf-8", extra=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if self._authed():
            self.send_header("Set-Cookie", "mospin=%s; Path=/; SameSite=Strict" % STATE["pin"])
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _page(self, title, inner):
        return "<!doctype html><meta name=viewport content='width=device-width'><title>%s</title><style>%s</style>" \
               "<h1>%s</h1>%s<p><small>%s · %s</small>" % (html.escape(title), CSS, html.escape(title), inner,
                                                           VERSION_NAME, html.escape(info.hostname()))

    def _resolve(self, rel):
        parts = [p for p in rel.split("/") if p]
        if not parts or parts[0] not in ROOTS:
            return None
        base = os.path.realpath(paths.USER_DIRS[ROOTS[parts[0]]])
        full = os.path.realpath(os.path.join(base, *parts[1:]))
        if full != base and not full.startswith(base + os.sep):
            return None
        return full

    def do_GET(self):
        STATE["requests"] += 1
        q = urllib.parse.urlparse(self.path)
        if not self._authed():
            form = "<form><p>Enter the PIN shown on the MicroOS screen:</p><input name=pin inputmode=numeric> " \
                   "<button class=b>Open</button></form>"
            return self._send(401, self._page("MicroOS File Sharing", form))
        path = urllib.parse.unquote(q.path)
        if path == "/status.json":
            m = info.meminfo()
            st = {"version": VERSION_NAME, "uptime": info.uptime(), "temp": info.cpu_temp(), "load": info.loadavg(),
                  "mem_used": m["used"], "mem_total": m["total"], "time": time.time()}
            return self._send(200, json.dumps(st), "application/json")
        if path in ("/", ""):
            m = info.meminfo()
            t = info.cpu_temp()
            items = "".join("<li><a href='/%s/'>%s</a></li>" % (k, v) for k, v in ROOTS.items())
            status = "<p>Uptime %s · RAM %s / %s · %s · load %s</p><p><a href='/status.json'>status.json</a></p>" % (
                util.human_time(info.uptime()), util.human_size(m["used"]), util.human_size(m["total"]),
                ("%.1f °C" % t) if t is not None else "", " ".join(info.loadavg()))
            return self._send(200, self._page("MicroOS on %s" % info.hostname(), status + "<ul>%s</ul>" % items))
        full = self._resolve(path)
        if not full or not os.path.exists(full):
            return self._send(404, self._page("Not found", "<a href='/'>Home</a>"))
        if os.path.isdir(full):
            rows = []
            for n in sorted(os.listdir(full)):
                if n.startswith("."):
                    continue
                p = os.path.join(full, n)
                href = urllib.parse.quote(path.rstrip("/") + "/" + n) + ("/" if os.path.isdir(p) else "")
                size = "" if os.path.isdir(p) else " <small>%s</small>" % util.human_size(os.path.getsize(p))
                rows.append("<li><a href='%s'>%s%s</a>%s</li>" % (href, html.escape(n), "/" if os.path.isdir(p) else "", size))
            up = "<form method=post enctype=multipart/form-data><input type=file name=f> <button class=b>Upload</button></form>" \
                if path.strip("/").split("/")[0] == "downloads" else ""
            return self._send(200, self._page(path, "<a href='/'>⌂ Home</a>" + up + "<ul>%s</ul>" % "".join(rows)))
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(os.path.getsize(full)))
        self.send_header("Content-Disposition", "attachment; filename=\"%s\"" % os.path.basename(full).replace('"', ""))
        self.end_headers()
        with open(full, "rb") as f:
            shutil.copyfileobj(f, self.wfile, 65536)

    def do_POST(self):
        """Upload into Downloads (multipart, single file, max 500 MB)."""
        if not self._authed():
            return self._send(401, "PIN required", "text/plain")
        path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        if path.strip("/").split("/")[0] != "downloads":
            return self._send(403, "Uploads go to /downloads/ only", "text/plain")
        length = int(self.headers.get("Content-Length") or 0)
        ctype = self.headers.get("Content-Type", "")
        if "boundary=" not in ctype or length <= 0 or length > 500 * 1024 * 1024:
            return self._send(400, "bad upload", "text/plain")
        boundary = ctype.split("boundary=")[1].strip('"').encode()
        data = self.rfile.read(length)
        part = data.split(b"--" + boundary)[1]
        head, _, body = part.partition(b"\r\n\r\n")
        body = body.rsplit(b"\r\n", 1)[0]
        import re
        m = re.search(rb'filename="([^"]*)"', head)
        name = os.path.basename((m.group(1) if m else b"upload").decode("utf8", "replace")) or "upload"
        dest = os.path.join(paths.USER_DIRS["Downloads"], name)
        k = 1
        while os.path.exists(dest):
            root, ext = os.path.splitext(name)
            dest = os.path.join(paths.USER_DIRS["Downloads"], "%s (%d)%s" % (root, k, ext))
            k += 1
        with open(dest, "wb") as f:
            f.write(body)
        if STATE.get("shell"):
            STATE["shell"].notifications.post("filesharing", "File received", os.path.basename(dest))
        self._send(303, "", extra={"Location": "/downloads/"})


def running():
    return _server is not None


def url():
    ips = [ip for i, ip in info.ip_addresses()]
    host = ips[0] if ips else info.hostname() + ".local"
    return "http://%s:%d/?pin=%s" % (host, STATE["port"], STATE["pin"])


def start(shell):
    global _server, _thread
    if _server:
        return True
    port = shell.settings["net.file_sharing_port"]
    try:
        _server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    except OSError as e:
        shell.toast("File sharing failed: %s" % e.strerror)
        return False
    _server.daemon_threads = True
    STATE.update(pin="%06d" % secrets.randbelow(1000000), port=port, started=time.time(), shell=shell)
    _thread = threading.Thread(target=_server.serve_forever, daemon=True)
    _thread.start()
    shell.settings.set("net.file_sharing", True)
    shell.notifications.post("filesharing", "File sharing is on", "%s  PIN %s" % (url().split("?")[0], STATE["pin"]),
                             key="sharing", persistent=True, action=lambda: shell.launch("filesharing"))
    return True


def stop(shell):
    global _server
    if _server:
        srv = _server
        _server = None
        threading.Thread(target=srv.shutdown, daemon=True).start()
        srv.server_close()
    shell.settings.set("net.file_sharing", False)
    shell.notifications.remove(key="sharing")
