"""Screen Cast - receive a PC screen in MicroOS.

The PC's browser captures the screen with getDisplayMedia(), scales it to
the Pi's screen size, JPEG-encodes it and POSTs each frame to this app's
small HTTPS server.  The next frame is only sent after the previous one was
accepted, so a slow Pi never builds up lag.  JPEG decoding happens in the
server thread; the UI thread only blits the latest decoded frame.

HTTPS is needed because browsers only allow screen capture on secure pages;
a self-signed certificate is generated on first use (one browser warning).
"""
import io
import json
import os
import secrets
import socket
import ssl
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pygame

from microos.core import util, log
from microos.hardware import info
from microos.launcher.appbase import App as BaseApp
from microos.store.catalog import app_data_dir

L = log.get("cast")
PORT = 8443

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>MicroOS Screen Cast</title><style>
body{font-family:system-ui,sans-serif;background:#08080c;color:#eef;max-width:560px;margin:40px auto;padding:0 16px}
h1{font-size:22px}input{font-size:28px;width:5em;text-align:center;letter-spacing:.3em;padding:6px;border-radius:10px;border:1px solid #445;background:#16161e;color:#fff}
button{font-size:18px;background:#2f7bff;color:#fff;border:0;border-radius:24px;padding:12px 26px;margin:14px 8px 0 0;cursor:pointer}
button.stop{background:#e44}small,#s{color:#99a}video{display:none}</style></head><body>
<h1>Cast this screen to <span id="n">MicroOS</span></h1>
<p>Code shown on the Pi:</p><input id="pin" maxlength="4" inputmode="numeric" autofocus>
<div><button id="go">Share screen</button><button id="stop" class="stop" style="display:none">Stop</button></div>
<p id="s"></p><small>Display only. Works in Chrome, Edge and Firefox on a computer.</small>
<video id="v" muted playsinline></video><canvas id="c" style="display:none"></canvas>
<script>
let stream=null, running=false, q=0.6;
const s=document.getElementById('s'), v=document.getElementById('v'), c=document.getElementById('c');
fetch('/name').then(r=>r.text()).then(t=>document.getElementById('n').textContent=t);
document.getElementById('go').onclick=async()=>{
  const pin=document.getElementById('pin').value.trim();
  const r=await fetch('/info?pin='+pin); if(!r.ok){s.textContent='Wrong code - check the Pi screen.';return;}
  const info=await r.json();
  if(!navigator.mediaDevices||!navigator.mediaDevices.getDisplayMedia){s.textContent='This browser cannot share the screen here. Use Chrome, Edge or Firefox on a computer.';return;}
  try{stream=await navigator.mediaDevices.getDisplayMedia({video:{frameRate:15},audio:false});}catch(e){s.textContent='Sharing was cancelled.';return;}
  v.srcObject=stream; await v.play(); running=true;
  stream.getVideoTracks()[0].onended=stop;
  document.getElementById('go').style.display='none'; document.getElementById('stop').style.display='';
  let frames=0,t0=performance.now();
  const ctx=c.getContext('2d');
  while(running){
    const t=performance.now();
    const sc=Math.min(info.w/v.videoWidth, info.h/v.videoHeight, 1);
    const w=Math.max(2,Math.round(v.videoWidth*sc)), h=Math.max(2,Math.round(v.videoHeight*sc));
    if(c.width!=w||c.height!=h){c.width=w;c.height=h;}
    ctx.drawImage(v,0,0,w,h);
    const blob=await new Promise(res=>c.toBlob(res,'image/jpeg',q));
    try{const r=await fetch('/frame?pin='+pin,{method:'POST',body:blob}); if(r.status==409){s.textContent='Someone else is casting to this device.';stop();break;} if(!r.ok){stop();break;}}
    catch(e){s.textContent='Connection to the Pi was lost.';stop();break;}
    const dt=performance.now()-t; q = dt>180 ? Math.max(0.35,q-0.05) : Math.min(0.75,q+0.02);
    frames++; if(performance.now()-t0>1000){s.textContent='Casting - '+frames+' fps';frames=0;t0=performance.now();}
    if(dt<66) await new Promise(r=>setTimeout(r,66-dt));
  }
};
async function stop(){running=false; if(stream){stream.getTracks().forEach(t=>t.stop());stream=null;}
  try{await fetch('/stop?pin='+document.getElementById('pin').value,{method:'POST'});}catch(e){}
  document.getElementById('go').style.display=''; document.getElementById('stop').style.display='none';
  if(!s.textContent.startsWith('Someone')) s.textContent='Stopped.';}
document.getElementById('stop').onclick=stop;
</script></body></html>"""


def ensure_cert(d):
    cert, key = os.path.join(d, "cert.pem"), os.path.join(d, "key.pem")
    if not (os.path.exists(cert) and os.path.exists(key)):
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
                        "-nodes", "-days", "3650", "-subj", "/CN=MicroOS Screen Cast", "-keyout", key, "-out", cert],
                       check=True, capture_output=True, timeout=60)
        os.chmod(key, 0o600)
    return cert, key


class Server:
    def __init__(self, app):
        self.app = app
        self.pin = "%04d" % secrets.randbelow(10000)
        self.frame = None
        self.frame_no = 0
        self.sender = None
        self.last = 0.0
        self.fps = 0.0
        self._count = 0
        self._t0 = time.monotonic()
        self.error = None
        self.httpd = None

    def start(self):
        try:
            cert, key = ensure_cert(app_data_dir("cast"))
        except Exception as e:
            self.error = "Could not create a security certificate: %s" % e
            return
        srv = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _q(self):
                from urllib.parse import urlparse, parse_qs
                u = urlparse(self.path)
                return u.path, parse_qs(u.query)

            def _send(self, code, body=b"", ctype="text/plain"):
                if isinstance(body, str):
                    body = body.encode()
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _ok_pin(self, q):
                return q.get("pin", [""])[0] == srv.pin

            def do_GET(self):
                path, q = self._q()
                if path == "/":
                    return self._send(200, PAGE, "text/html; charset=utf-8")
                if path == "/name":
                    return self._send(200, info.hostname())
                if path == "/info":
                    if not self._ok_pin(q):
                        return self._send(403, "wrong code")
                    w, h = srv.app.target
                    return self._send(200, json.dumps({"w": w, "h": h}), "application/json")
                self._send(404, "not found")

            def do_POST(self):
                path, q = self._q()
                n = int(self.headers.get("Content-Length") or 0)
                data = self.rfile.read(n) if 0 < n <= 4 * 1024 * 1024 else b""
                if not self._ok_pin(q):
                    return self._send(403, "wrong code")
                who = self.client_address[0]
                if path == "/stop":
                    if srv.sender == who:
                        srv.sender = None
                        srv.frame = None
                        util.wake()
                    return self._send(204)
                if path != "/frame" or not data:
                    return self._send(400, "bad request")
                if srv.sender and srv.sender != who and time.monotonic() - srv.last < 5:
                    return self._send(409, "busy")
                try:
                    img = pygame.image.load(io.BytesIO(data), "frame.jpg")
                except pygame.error:
                    return self._send(400, "bad image")
                srv.sender = who
                srv.frame = img
                srv.frame_no += 1
                srv.last = time.monotonic()
                srv._count += 1
                if srv.last - srv._t0 >= 1.0:
                    srv.fps = srv._count / (srv.last - srv._t0)
                    srv._count, srv._t0 = 0, srv.last
                util.wake()
                self._send(204)

        try:
            httpd = ThreadingHTTPServer(("0.0.0.0", PORT), H)
        except OSError as e:
            self.error = "Port %d is busy: %s" % (PORT, e.strerror)
            return
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
        httpd.daemon_threads = True
        self.httpd = httpd
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        L.info("screen cast listening on %d", PORT)

    def stop(self):
        if self.httpd:
            h = self.httpd
            self.httpd = None
            threading.Thread(target=h.shutdown, daemon=True).start()
            h.server_close()


class App(BaseApp):
    keep_alive = True

    def __init__(self, shell, info_):
        super().__init__(shell, info_)
        self.server = None
        self.target = shell.canvas.get_size()
        self.controls_until = 0
        self.scaled = None
        self.scaled_key = None

    @property
    def fullscreen(self):
        return bool(self.server and self.server.frame is not None)

    @property
    def keep_screen_on(self):
        return self.fullscreen

    def open(self, intent=None):
        if self.server is None:
            self.server = Server(self)
            self.server.start()

    def close(self):
        if self.server:
            self.server.stop()
            self.server = None

    def addresses(self):
        ips = [ip for iface, ip in info.ip_addresses() if not iface.startswith(("docker", "veth"))]
        return ["https://%s:%d" % (ip, PORT) for ip in ips] or ["https://%s.local:%d" % (info.hostname(), PORT)]

    def draw(self, ui, rect):
        t = ui.t
        self.target = ui.surf.get_size()
        srv = self.server
        if srv and srv.frame is not None and time.monotonic() - srv.last > 6:
            srv.frame = None          # sender went away
            srv.sender = None
        if srv and srv.frame is not None:
            return self.draw_cast(ui, rect)
        content, _ = self.header(ui, rect, "Screen Cast")
        if srv is None or srv.error:
            ui.empty(content, "warning", "Screen Cast could not start", srv.error if srv else "")
            return
        from microos.settings.form import Form
        f = Form(ui, content, "cast:form")

        def code(r):
            ui.label("Code", r.centerx, r.y + ui.dp(8), 13, t["text2"], anchor="mt")
            ui.label(" ".join(srv.pin), r.centerx, r.y + ui.dp(28), 40, t["accent"], True, anchor="mt")
        f.custom(ui.dp(90), code)
        f.section("On your PC, open in Chrome, Edge or Firefox")
        for a in self.addresses():
            f.custom(ui.dp(34), lambda r, a=a: ui.label(a, r.centerx, r.centery, 16, t["text"], True, anchor="c", maxw=r.w))
        f.text("First time only: the browser warns that the connection isn't private (the Pi uses its own "
               "certificate). Click Advanced → Continue, or Advanced → Accept the risk.")
        f.text("Then enter the code, press Share screen and choose what to show. The PC and the Pi must be on the "
               "same network. Display only - the Pi can't control the PC.")
        if not info.ip_addresses():
            f.text("This Pi is not connected to a network yet - connect Wi-Fi first.", color=t["warn"])
            if f.row("Wi-Fi settings", None, "wifi"):
                self.shell.launch("wifi")
        if f.row("New code", "Stop anyone who has the old code", "refresh"):
            srv.pin = "%04d" % secrets.randbelow(10000)
        f.finish()
        ui.request_tick(ui.now + 1.0)

    def draw_cast(self, ui, rect):
        srv = self.server
        W, H = ui.surf.get_size()
        ui.surf.fill((0, 0, 0))
        img = srv.frame
        iw, ih = img.get_size()
        if (iw, ih) != (W, H):
            key = (srv.frame_no, W, H)
            if self.scaled_key != key:
                s = min(W / float(iw), H / float(ih))
                self.scaled = pygame.transform.scale(img, (max(1, int(iw * s)), max(1, int(ih * s))))
                self.scaled_key = key
            img = self.scaled
        ui.surf.blit(img, img.get_rect(center=(W // 2, H // 2)))
        ui.region("cast:screen", pygame.Rect(0, 0, W, H))
        if ui.clicked("cast:screen") or any(k.key in ("enter", "space") for k in ui.keys):
            self.controls_until = ui.now + 4
        if ui.now < self.controls_until:
            bar = pygame.Rect(0, H - ui.dp(56), W, ui.dp(56))
            ui.rect(bar, (0, 0, 0, 170))
            ui.label("Casting from %s · %.0f fps" % (srv.sender, srv.fps), ui.dp(16), bar.centery, 13, (240, 240, 245), anchor="ml",
                     maxw=W - ui.dp(150))
            if ui.button("cast:stop", (W - ui.dp(120), bar.y + ui.dp(10), ui.dp(104), ui.dp(36)), "Stop", "danger"):
                srv.pin = "%04d" % secrets.randbelow(10000)   # cut off the sender
                srv.frame = None
                srv.sender = None
            ui.request_tick(self.controls_until)
        ui.request_tick(ui.now + 1.0)
