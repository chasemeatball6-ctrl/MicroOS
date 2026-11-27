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
<p id="s"></p><small>Works in Chrome, Edge and Firefox on a computer. Share your <b>entire screen</b> if you want to control it from the Pi.</small>
<div id="ctl" style="display:none;margin-top:22px;padding:14px;border-radius:14px;background:#16161e">
<b>Optional: control this PC from the Pi's touchscreen, mouse and keyboard</b>
<p style="margin:8px 0 4px"><b>Windows:</b> press <kbd>Win</kbd>+<kbd>R</kbd>, paste this and press Enter (a small window opens; close it to stop):</p>
<code id="win" style="display:block;word-break:break-all;background:#000;padding:8px;border-radius:8px;font-size:12px"></code>
<button id="copy" style="font-size:14px;padding:8px 16px">Copy command</button>
<p style="margin:12px 0 4px"><b>Linux (X11):</b> <code id="lin" style="word-break:break-all;font-size:12px"></code> <small>(needs xdotool)</small></p>
<p style="margin:8px 0 0"><small>Mac: control from the Pi is not supported yet. Nothing is installed on your PC.</small></p></div>
<video id="v" muted playsinline></video><canvas id="c" style="display:none"></canvas>
<script>
let stream=null, running=false, q=0.6;
const s=document.getElementById('s'), v=document.getElementById('v'), c=document.getElementById('c');
fetch('/name').then(r=>r.text()).then(t=>document.getElementById('n').textContent=t);
document.getElementById('go').onclick=async()=>{
  const pin=document.getElementById('pin').value.trim();
  const r=await fetch('/info?pin='+pin); if(!r.ok){s.textContent='Wrong code - check the Pi screen.';return;}
  const info=await r.json();
  const base='https://'+location.host;
  document.getElementById('win').textContent="powershell -NoExit -ep bypass -c \"[Net.ServicePointManager]::ServerCertificateValidationCallback={$true};[Net.ServicePointManager]::SecurityProtocol='Tls12';iex(irm '"+base+"/control.ps1?pin="+pin+"')\"";
  document.getElementById('lin').textContent="curl -sk '"+base+"/control.py?pin="+pin+"' | python3 -";
  document.getElementById('ctl').style.display='';
  document.getElementById('copy').onclick=()=>navigator.clipboard.writeText(document.getElementById('win').textContent).then(()=>{document.getElementById('copy').textContent='Copied';});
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


HELPER_PS1 = r"""# MicroOS Screen Cast - let the Pi control this Windows PC (mouse + keyboard).
# Started by the one-line command shown on the cast page. Close this window to stop.
$ErrorActionPreference = 'Continue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
[Net.ServicePointManager]::ServerCertificateValidationCallback = { $true }
$base = '__BASE__'; $pin = '__PIN__'
Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices;
public static class MosInput {
  [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx; public int dy; public uint mouseData; public uint dwFlags; public uint time; public IntPtr extra; }
  [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr extra; }
  [StructLayout(LayoutKind.Explicit)] public struct UNION { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
  [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public UNION u; }
  [DllImport("user32.dll")] static extern uint SendInput(uint n, INPUT[] i, int size);
  [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
  public static void Init() { SetProcessDPIAware(); }
  static void Send(INPUT i) { SendInput(1, new INPUT[] { i }, Marshal.SizeOf(typeof(INPUT))); }
  public static void Mouse(uint flags, int x, int y, int data) { INPUT i = new INPUT(); i.type = 0; i.u.mi.dx = x; i.u.mi.dy = y; i.u.mi.mouseData = (uint)data; i.u.mi.dwFlags = flags; Send(i); }
  public static void Key(ushort vk, bool up) { INPUT i = new INPUT(); i.type = 1; i.u.ki.wVk = vk; i.u.ki.dwFlags = up ? 2u : 0u; Send(i); }
  public static void Text(string s) { foreach (char c in s) { INPUT i = new INPUT(); i.type = 1; i.u.ki.wScan = c; i.u.ki.dwFlags = 4; Send(i); i.u.ki.dwFlags = 6; Send(i); } }
}
"@
[MosInput]::Init()
$vk = @{ enter=0x0D; backspace=0x08; tab=0x09; esc=0x1B; space=0x20; left=0x25; up=0x26; right=0x27; down=0x28; delete=0x2E;
         home=0x24; end=0x23; pageup=0x21; pagedown=0x22; ctrl=0x11; alt=0x12; shift=0x10; win=0x5B; f5=0x74; f11=0x7A }
$btn = @{ left=@(0x2,0x4); right=@(0x8,0x10); middle=@(0x20,0x40) }
function Pos($e) { [MosInput]::Mouse(0x8001, [int]($e.x * 65535), [int]($e.y * 65535), 0) }
Write-Host "MicroOS: the Pi can now control this PC. Close this window to stop." -ForegroundColor Cyan
$since = 0
while ($true) {
  try { $r = Invoke-RestMethod -Uri "$base/control?pin=$pin&since=$since" -TimeoutSec 30 }
  catch { Write-Host "Waiting for the Pi... ($($_.Exception.Message))"; Start-Sleep -Seconds 2; continue }
  $since = $r.seq
  foreach ($e in $r.events) {
    switch ($e.t) {
      'move'   { Pos $e }
      'down'   { Pos $e; [MosInput]::Mouse($btn[$e.b][0], 0, 0, 0) }
      'up'     { Pos $e; [MosInput]::Mouse($btn[$e.b][1], 0, 0, 0) }
      'click'  { Pos $e; [MosInput]::Mouse($btn[$e.b][0], 0, 0, 0); [MosInput]::Mouse($btn[$e.b][1], 0, 0, 0) }
      'scroll' { [MosInput]::Mouse(0x800, 0, 0, [int]($e.dy * 120)) }
      'text'   { [MosInput]::Text($e.s) }
      'key'    {
        $mods = @($e.mods | Where-Object { $_ })
        foreach ($m in $mods) { [MosInput]::Key($vk[$m], $false) }
        $code = $vk[$e.k]; if (-not $code -and $e.k.Length -eq 1) { $code = [int][char]$e.k.ToUpper() }
        if ($code) { [MosInput]::Key($code, $false); [MosInput]::Key($code, $true) }
        [array]::Reverse($mods); foreach ($m in $mods) { [MosInput]::Key($vk[$m], $true) }
      }
    }
  }
}
"""

HELPER_PY = r"""# MicroOS Screen Cast - let the Pi control this Linux PC (X11, needs xdotool).
# Run with:  curl -sk 'URL' | python3 -     Stop with Ctrl+C.
import json, ssl, subprocess, sys, time, urllib.request
BASE, PIN = '__BASE__', '__PIN__'
ctx = ssl._create_unverified_context()
def xdo(*a):
    subprocess.run(['xdotool'] + [str(x) for x in a], check=False)
try:
    geo = subprocess.run(['xdotool', 'getdisplaygeometry'], capture_output=True, text=True, check=True).stdout.split()
except (OSError, subprocess.CalledProcessError):
    sys.exit('xdotool is needed: sudo apt install xdotool')
W, H = int(geo[0]), int(geo[1])
KEYS = {'enter': 'Return', 'backspace': 'BackSpace', 'tab': 'Tab', 'esc': 'Escape', 'space': 'space', 'left': 'Left',
        'right': 'Right', 'up': 'Up', 'down': 'Down', 'delete': 'Delete', 'home': 'Home', 'end': 'End',
        'pageup': 'Prior', 'pagedown': 'Next', 'f5': 'F5', 'f11': 'F11'}
BTN = {'left': 1, 'middle': 2, 'right': 3}
print('MicroOS: the Pi can now control this PC. Press Ctrl+C to stop.')
since = 0
while True:
    try:
        with urllib.request.urlopen('%s/control?pin=%s&since=%d' % (BASE, PIN, since), context=ctx, timeout=30) as r:
            d = json.loads(r.read())
    except Exception as e:
        print('Waiting for the Pi...', e); time.sleep(2); continue
    since = d['seq']
    for e in d['events']:
        t = e['t']
        if 'x' in e:
            xdo('mousemove', int(e['x'] * (W - 1)), int(e['y'] * (H - 1)))
        if t == 'down': xdo('mousedown', BTN[e['b']])
        elif t == 'up': xdo('mouseup', BTN[e['b']])
        elif t == 'click': xdo('click', BTN[e['b']])
        elif t == 'scroll': xdo('click', '--repeat', abs(int(e['dy'])), 4 if e['dy'] > 0 else 5)
        elif t == 'text': xdo('type', '--delay', 5, e['s'])
        elif t == 'key':
            k = KEYS.get(e['k'], e['k'])
            xdo('key', '+'.join([m.replace('win', 'super') for m in e.get('mods', [])] + [k]))
"""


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
        self.cond = threading.Condition()
        self.events = []          # (seq, event)
        self.seq = 0
        self.helper_seen = 0.0
        self.helper_addr = None

    def push(self, ev):
        with self.cond:
            self.seq += 1
            self.events.append((self.seq, ev))
            del self.events[:-400]
            self.cond.notify_all()

    def helper_active(self):
        return time.monotonic() - self.helper_seen < 35

    def wait_events(self, since, timeout=20):
        end = time.monotonic() + timeout
        with self.cond:
            if (since <= 0 and self.seq > 0) or since > self.seq:   # new helper / Pi restarted: skip old events
                return self.seq, []
            while not any(s > since for s, _ in self.events) and time.monotonic() < end:
                self.cond.wait(max(0.05, end - time.monotonic()))
            evs = [e for s, e in self.events if s > since]
            return self.seq, evs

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
                if path in ("/control.ps1", "/control.py"):
                    if not self._ok_pin(q):
                        return self._send(403, "wrong code")
                    host = self.headers.get("Host") or "%s:%d" % (srv.app.addresses()[0].split("//")[1].split(":")[0], PORT)
                    body = (HELPER_PS1 if path.endswith("ps1") else HELPER_PY).replace("__BASE__", "https://" + host).replace("__PIN__", srv.pin)
                    return self._send(200, body, "text/plain; charset=utf-8")
                if path == "/control":
                    if not self._ok_pin(q):
                        return self._send(403, "wrong code")
                    srv.helper_seen = time.monotonic()
                    srv.helper_addr = self.client_address[0]
                    util.wake()
                    try:
                        since = int(q.get("since", ["0"])[0])
                    except ValueError:
                        since = 0
                    seq, evs = srv.wait_events(since)
                    srv.helper_seen = time.monotonic()
                    return self._send(200, json.dumps({"seq": seq, "events": evs}), "application/json")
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
        self.keyboard_on = False
        self.right_mode = False
        self.scroll_mode = False
        self._dragging = False
        self._mouse_down = False
        self._scroll_acc = 0
        self._last_move = 0.0
        self.flash = None
        self.image_rect = None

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
               "same network. To also control the PC with touch, mouse and keyboard, see 'Control your PC from the Pi' below.")
        if not info.ip_addresses():
            f.text("This Pi is not connected to a network yet - connect Wi-Fi first.", color=t["warn"])
            if f.row("Wi-Fi settings", None, "wifi"):
                self.shell.launch("wifi")
        if srv.helper_active():
            f.row("PC control connected", "From %s - start sharing to use it" % srv.helper_addr, "mouse", "check", True)
        if f.row("Control your PC from the Pi", "Optional - one command on the PC", "mouse"):
            self._how_dialog()
        if f.row("New code", "Stop anyone who has the old code", "refresh"):
            srv.pin = "%04d" % secrets.randbelow(10000)
        f.finish()
        ui.request_tick(ui.now + 1.0)

    # ------------------------------------------------------------ casting + remote control
    def _send_pos(self, srv, t, nx, ny, **kw):
        ev = {"t": t, "x": round(nx, 4), "y": round(ny, 4)}
        ev.update(kw)
        srv.push(ev)

    def draw_cast(self, ui, rect):
        srv = self.server
        t = ui.t
        W, H = ui.surf.get_size()
        kb = self.keyboard_on and srv.helper_active()
        osk_h = self.shell.osk.height(ui) if kb and self.shell.osk_visible() else 0
        area = pygame.Rect(0, 0, W, H - osk_h)
        ui.surf.fill((0, 0, 0))
        img = srv.frame
        iw, ih = img.get_size()
        s = min(area.w / float(iw), area.h / float(ih))
        tw, th = max(1, int(iw * s)), max(1, int(ih * s))
        if (tw, th) != (iw, ih):
            key = (srv.frame_no, tw, th)
            if self.scaled_key != key:
                self.scaled = pygame.transform.scale(img, (tw, th))
                self.scaled_key = key
            img = self.scaled
        ir = img.get_rect(center=area.center)
        ui.surf.blit(img, ir)
        self.image_rect = ir
        ctrl = srv.helper_active()
        ui.region("cast:screen", area, drag=True)

        def norm(x, y):
            return (min(1.0, max(0.0, (x - ir.x) / float(max(1, ir.w)))), min(1.0, max(0.0, (y - ir.y) / float(max(1, ir.h)))))
        if ctrl:
            ev = ui.ev
            inside = ir.collidepoint(ui.px, ui.py)
            if ui.src == "mouse":
                # a mouse on the Pi moves and clicks the PC mouse 1:1
                if ev is not None and ev.type in ("hover", "move") and inside and ui.now - self._last_move > 0.03:
                    self._last_move = ui.now
                    self._send_pos(srv, "move", *norm(ui.px, ui.py))
                if ui.pressed and ui.active == "cast:screen" and inside:
                    self._send_pos(srv, "down", *norm(ui.px, ui.py), b="left")
                    self._mouse_down = True
                if ui.released and self._mouse_down:
                    self._send_pos(srv, "up", *norm(ui.px, ui.py), b="left")
                    self._mouse_down = False
                if ui.rclick and inside:
                    self._send_pos(srv, "click", *norm(ui.px, ui.py), b="right")
                if ui.wheel_y and inside:
                    srv.push({"t": "scroll", "dy": int(ui.wheel_y)})
            elif ui.active == "cast:screen":
                # touch: tap = click, long press = right click, drag = drag (or scroll in scroll mode)
                if ui.long and inside:
                    self._send_pos(srv, "click", *norm(ui.press_x, ui.press_y), b="right")
                    self.flash = (ui.press_x, ui.press_y, ui.now, "R")
                elif ui.tapped and inside:
                    b = "right" if self.right_mode else "left"
                    self._send_pos(srv, "click", *norm(ui.px, ui.py), b=b)
                    self.flash = (ui.px, ui.py, ui.now, "R" if b == "right" else "")
                    self.right_mode = False
                elif ui.down and ui.moved:
                    if self.scroll_mode:
                        self._scroll_acc += ui.dy
                        step = ui.dp(28)
                        while abs(self._scroll_acc) >= step:
                            srv.push({"t": "scroll", "dy": 1 if self._scroll_acc > 0 else -1})
                            self._scroll_acc -= step if self._scroll_acc > 0 else -step
                    else:
                        if not self._dragging:
                            self._dragging = True
                            self._send_pos(srv, "down", *norm(ui.press_x, ui.press_y), b="left")
                        if ui.now - self._last_move > 0.03:
                            self._last_move = ui.now
                            self._send_pos(srv, "move", *norm(ui.px, ui.py))
                if ui.released:
                    if self._dragging:
                        self._send_pos(srv, "up", *norm(ui.px, ui.py), b="left")
                    self._dragging = False
                    self._scroll_acc = 0
            # keyboard (USB keyboard on the Pi, or the on-screen keyboard) types on the PC
            rest = []
            for k in ui.keys:
                mods = sorted(m for m in k.mods if m in ("ctrl", "alt", "shift"))
                if k.key == "super":
                    rest.append(k)              # Super/Win key still goes to the Pi (home)
                elif k.char and k.char not in "\n\t" and not ({"ctrl", "alt"} & set(mods)):
                    srv.push({"t": "text", "s": k.char})
                else:
                    name = {"\n": "enter"}.get(k.char, k.key)
                    srv.push({"t": "key", "k": name, "mods": mods})
            ui.keys = rest
            ui.nav_mode = False          # arrows went to the PC, don't move a focus ring on the Pi
            if kb:
                ui.focus = "cast:kbd"
                ui.focus_seen = True
        elif ui.clicked("cast:screen"):
            self.controls_until = ui.now + 6
        # touch feedback
        if self.flash and ui.now - self.flash[2] < 0.35:
            fx, fy, _, lab = self.flash
            pygame.draw.circle(ui.surf, t["accent"], (fx, fy), ui.dp(18), max(2, ui.dp(3)))
            if lab:
                ui.label(lab, fx, fy, 11, t["accent"], True, anchor="c")
            ui.request_tick(ui.now + 0.05)
        self._toolbar(ui, W, ctrl)
        ui.request_tick(ui.now + 1.0)

    def _toolbar(self, ui, W, ctrl):
        t = ui.t
        srv = self.server
        # small handle at the top centre: always there, opens the toolbar
        hr = pygame.Rect(0, 0, ui.dp(150), ui.dp(26))
        hr.midtop = (W // 2, ui.dp(14))     # below the top-edge strip that pulls down the shade
        ui.region("cast:handle", hr)
        ui.rect(hr, (0, 0, 0, 150), ui.dp(13))
        ui.label(("Controlling PC" if ctrl else "Casting") + "  ▾", hr.centerx, hr.centery, 11, (235, 238, 245), True, anchor="c")
        if ui.clicked("cast:handle"):
            self.controls_until = 0 if ui.now < self.controls_until else ui.now + 8
        if ui.now >= self.controls_until:
            return
        items = []
        if ctrl:
            items += [("kbd", "keyboard", "Keyboard", self.keyboard_on), ("right", "mouse", "Right-click", self.right_mode),
                      ("scroll", "sort", "Scroll mode", self.scroll_mode)]
        else:
            items += [("how", "info", "Control PC…", False)]
        items += [("stop", "stop", "Stop", False), ("exit", "back", "Exit", False)]
        bw = ui.dp(112)
        bar = pygame.Rect(0, 0, bw * len(items) + ui.dp(16), ui.dp(64))
        bar.midtop = (W // 2, hr.bottom + ui.dp(4))
        ui.blocker("cast:bar", bar)
        ui.rect(bar, (*t["surface"], 235), ui.dp(18))
        for i, (bid, icon, label, on) in enumerate(items):
            r = pygame.Rect(bar.x + ui.dp(8) + i * bw, bar.y + ui.dp(6), bw - ui.dp(6), bar.h - ui.dp(12))
            rid = "cast:b:" + bid
            ui.region(rid, r, focusable=True)
            if on or ui.is_pressed(rid):
                pygame.draw.rect(ui.surf, t["accent"] if on else t["surface3"], r, border_radius=ui.dp(12))
            fg = (255, 255, 255) if on else t["text"]
            ui.icon(icon, (r.centerx, r.y + ui.dp(18)), 20, fg)
            ui.label(label, r.centerx, r.bottom - ui.dp(8), 10, fg, anchor="mb", maxw=r.w - 4)
            if ui.clicked(rid):
                self.controls_until = ui.now + 8
                if bid == "kbd":
                    self.keyboard_on = not self.keyboard_on
                    if not self.keyboard_on:
                        ui.focus = None
                elif bid == "right":
                    self.right_mode = not self.right_mode
                elif bid == "scroll":
                    self.scroll_mode = not self.scroll_mode
                elif bid == "how":
                    self._how_dialog()
                elif bid == "stop":
                    srv.pin = "%04d" % secrets.randbelow(10000)   # cut off the sender and the helper
                    srv.frame = None
                    srv.sender = None
                    srv.helper_seen = 0
                    self.keyboard_on = False
                    ui.focus = None
                elif bid == "exit":
                    self.shell.go_home()
        ui.request_tick(self.controls_until)

    def _how_dialog(self):
        from microos.launcher.dialogs import Alert
        srv = self.server
        base = self.addresses()[0]
        self.shell.dialog(Alert("Control your PC from here",
                                "On the PC, the cast page shows a one-line command under 'Control this PC'.\n\n"
                                "Windows: press Win+R, paste it, press Enter. A small window opens; close it to stop.\n"
                                "Linux: run   curl -sk '%s/control.py?pin=%s' | python3 -   (needs xdotool)\n\n"
                                "Then tap = click, hold = right-click, drag = drag, and the toolbar has a keyboard and "
                                "scroll mode. A mouse or keyboard plugged into the Pi works too. Share your entire screen so "
                                "positions match." % (base, srv.pin)))
