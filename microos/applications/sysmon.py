"""MOS System Monitor: CPU, RAM, swap, temperature, frequency, throttling,
network traffic, process manager (kill), service manager (status/restart),
with small history graphs.  Samples every 2 s only while open."""
import os
import signal
import time

import pygame

from ..core import util, priv
from ..hardware import info
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm
from ..settings.form import Form

SERVICES = ["microos", "NetworkManager", "bluetooth", "ssh", "microos-filesharing", "systemd-timesyncd", "avahi-daemon"]


class App(BaseApp):
    keep_alive = False

    def __init__(self, shell, info_):
        super().__init__(shell, info_)
        self.tab = "overview"
        self.cpu = info.CPU()
        self.hist = {"cpu": [], "mem": [], "temp": []}
        self.last = 0
        self.snap = {}
        self.procs = []
        self.net_prev = None
        self.svc_task = None
        self.svc = {}

    def sample(self):
        c = self.cpu.usage()
        m = info.meminfo()
        tmp = info.cpu_temp()
        rx, tx = info.net_bytes()
        now = time.time()
        rate = (0, 0)
        if self.net_prev:
            dt = max(0.5, now - self.net_prev[0])
            rate = ((rx - self.net_prev[1]) / dt, (tx - self.net_prev[2]) / dt)
        self.net_prev = (now, rx, tx)
        self.snap = {"cpu": c, "mem": m, "temp": tmp, "freq": info.cpu_freq(), "load": info.loadavg(), "up": info.uptime(),
                     "rate": rate, "gov": info.governor()}
        for k, v in (("cpu", c), ("mem", 100.0 * m["used"] / max(1, m["total"])), ("temp", tmp or 0)):
            self.hist[k].append(v)
            del self.hist[k][:-60]
        if self.tab == "processes":
            ps = info.processes()
            prev = {p["pid"]: p["cpu"] for p in self.procs}
            for p in ps:
                p["dcpu"] = p["cpu"] - prev.get(p["pid"], p["cpu"])
            self.procs = sorted(ps, key=lambda p: (-p.get("dcpu", 0), -p["rss"]))

    def draw(self, ui, rect):
        t = ui.t
        if ui.now - self.last > 2:
            self.last = ui.now
            self.sample()
        ui.request_tick(self.last + 2.05)
        content, _ = self.header(ui, rect, "System Monitor")
        tab = ui.segmented("sm:tab", (content.x + ui.dp(8), content.y, content.w - ui.dp(16), ui.dp(34)),
                           [("overview", "Overview"), ("processes", "Processes"), ("services", "Services")], self.tab)
        if tab != self.tab:
            self.tab = tab
            self.last = 0
        body = pygame.Rect(content.x, content.y + ui.dp(40), content.w, content.h - ui.dp(40))
        getattr(self, "d_" + self.tab)(ui, body)

    def _graph(self, ui, r, data, color, maxv=100.0, label="", value=""):
        t = ui.t
        pygame.draw.rect(ui.surf, t["surface"], r, border_radius=ui.dp(12))
        ui.label(label, r.x + ui.dp(10), r.y + ui.dp(8), 12, t["text2"])
        ui.label(value, r.right - ui.dp(10), r.y + ui.dp(6), 16, t["text"], True, anchor="tr")
        g = pygame.Rect(r.x + ui.dp(8), r.y + ui.dp(32), r.w - ui.dp(16), r.h - ui.dp(40))
        if len(data) >= 2:
            pts = [(g.x + g.w * i / 59.0, g.bottom - g.h * min(1.0, v / maxv)) for i, v in enumerate(data[-60:])]
            off = g.w * (60 - len(data[-60:])) / 59.0
            pts = [(x + off, y) for x, y in pts]
            pygame.draw.lines(ui.surf, color, False, pts, max(1, ui.dp(2)))

    def d_overview(self, ui, body):
        t = ui.t
        s = self.snap
        m = s.get("mem", {"used": 0, "total": 1, "swap_total": 0, "swap_free": 0})
        f = Form(ui, body, "sm:ov")
        cols = 3 if body.w > ui.dp(560) else 1
        gh = ui.dp(110)

        def graphs(r):
            w = (r.w - ui.dp(8) * (cols - 1)) // cols
            items = [("CPU", self.hist["cpu"], t["accent"], 100, "%d%%" % s.get("cpu", 0)),
                     ("Memory", self.hist["mem"], t["accent2"], 100, "%s / %s" % (util.human_size(m["used"]), util.human_size(m["total"]))),
                     ("Temperature", self.hist["temp"], t["warn"], 90, ("%.1f°C" % s["temp"]) if s.get("temp") is not None else "n/a")]
            for i, (lab, data, col, mx, val) in enumerate(items):
                gr = pygame.Rect(r.x + (i % cols) * (w + ui.dp(8)), r.y + (i // cols) * (gh + ui.dp(8)), w, gh)
                self._graph(ui, gr, data, col, mx, lab, val)
        rows = (3 + cols - 1) // cols
        f.custom(rows * (gh + ui.dp(8)), graphs)
        f.info("CPU frequency", "%s MHz" % (s.get("freq") or "n/a"))
        f.info("CPU governor", s.get("gov", ""))
        f.info("Load average", " ".join(s.get("load", [])))
        f.info("Uptime", util.human_time(s.get("up", 0)))
        f.info("Swap (zram)", "%s / %s" % (util.human_size(m["swap_total"] - m["swap_free"]), util.human_size(m["swap_total"])))
        rx, tx = s.get("rate", (0, 0))
        f.info("Network", "↓ %s/s  ↑ %s/s" % (util.human_size(rx), util.human_size(tx)))
        f.info("MicroOS memory", util.human_size(info.own_rss()))
        f.info("Low-memory mode", "active" if self.shell.monitor.low_memory else "inactive")
        th = info.throttled()
        if th is not None:
            f.info("Power / throttling", "OK" if th == 0 else "Under-voltage or throttling detected (0x%x)" % th)
        f.finish()

    def d_processes(self, ui, body):
        t = ui.t
        rh = ui.dp(44)
        procs = self.procs[:80]
        off = ui.scroll_begin("sm:procs", body, len(procs) * rh)
        me = os.getuid()
        for i, p in enumerate(procs):
            r = pygame.Rect(body.x + ui.dp(4), body.y + i * rh - off, body.w - ui.dp(8), rh)
            if r.bottom < body.y or r.y > body.bottom:
                continue
            if ui.row("sm:p:%d" % p["pid"], r, p["name"], "PID %d · %s · cpu %d" % (p["pid"], util.human_size(p["rss"]), p.get("dcpu", 0)),
                      None, trailing="End" if p["uid"] == me and p["pid"] != os.getpid() else None):
                if p["uid"] == me and p["pid"] != os.getpid():
                    pid = p["pid"]
                    self.shell.dialog(Confirm("End %s?" % p["name"], "Unsaved data in this process will be lost.", "End process",
                                              lambda: self._kill(pid), danger=True))
        ui.scroll_end("sm:procs", len(procs) * rh)

    def _kill(self, pid):
        try:
            os.kill(pid, signal.SIGTERM)
            self.toast("Process ended")
        except OSError as e:
            self.toast(str(e))

    def d_services(self, ui, body):
        t = ui.t
        if self.svc_task is None or (self.svc_task.done and ui.now - self.svc_task.started > 5):
            if self.svc_task and self.svc_task.done:
                self.svc = self.svc_task.result or {}

            def run():
                out = {}
                for s in SERVICES:
                    rc, o, _ = util.run(["systemctl", "is-active", s], timeout=3)
                    out[s] = o.strip() or "unknown"
                return out
            self.svc_task = util.Task(run)
        f = Form(ui, body, "sm:svc")
        for s in SERVICES:
            st = self.svc.get(s, "…")
            if f.row(s, st, "gear", "Restart" if s != "microos" else None, icon_color=t["ok"] if st == "active" else t["text3"]):
                if s != "microos":
                    self.shell.dialog(Confirm("Restart %s?" % s, "", "Restart", lambda s=s: util.Task(priv.call, "service-restart", s)))
        f.text("Only MicroOS-related services can be restarted from here. Use the Terminal for anything else.")
        f.finish()
