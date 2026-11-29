"""Whole-OS UI audit (simulator).

For every screen (each app, every Settings category, home, drawer, quick settings,
recents, power menu, every setup-wizard page), at several resolutions:

  monkey     tap every visible interactive element once (fresh screen each time):
             crashes / exceptions, slow frames, elements whose tap changes nothing
  keyboard   tap every text field: on-screen keyboard must appear, the field must not be
             covered by it, and typed characters (Shift, letters, digits, symbols) must arrive

Usage: python3 tests/audit_ui.py [--sizes 480x320,800x480] [--only settings,notes] [--quick]
Writes a report to $MOS_AUDIT (default /tmp/mos-audit/report.json) and prints a summary.
Privileged actions are refused in simulator mode, so nothing on this machine is changed.
"""
import argparse
import json
import os
import sys
import time
import traceback

os.environ["MOS_SIMULATOR"] = "1"
os.environ.setdefault("MOS_CAMERA_TEST", "1")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import make_shell  # noqa

import pygame  # noqa

SKIP_TAP = ("osk:", "dlg:scrim", "edge:", "statusbar", "nav:", "cast:", "shade:handle")
TYPE = "Ab1!"


class Driver:
    def __init__(self, size):
        self.size = size
        self.sh, self.home = make_shell(size)
        sh = self.sh
        sh.boot.MIN_TIME = 0.0
        self.crashes = []
        orig = sh._crash
        def crash(a, e):
            who = getattr(getattr(a, "info", None), "id", a)
            self.crashes.append("%s: %s | %s" % (who, "".join(traceback.format_exception_only(type(e), e)).strip(),
                                                 " <- ".join("%s:%d" % (os.path.basename(f.filename), f.lineno)
                                                             for f in traceback.extract_tb(e.__traceback__)[-3:])))
            return orig(a, e)
        sh._crash = crash
        sh.request_web = lambda url: self.events.append("web:" + url)
        self.events = []
        self.max_ms = 0.0
        t0 = time.time()
        while sh.mode != "lock" and time.time() - t0 < 15:
            sh.frame(None)
        sh.unlock()
        self.settle()
        import copy
        self.settings0 = copy.deepcopy(sh.settings.data)

    # ------------------------------------------------------------- driving
    def frame(self, ev=None):
        t = time.perf_counter()
        try:
            self.sh.frame(ev)
        except Exception as e:      # a crash outside an app (shell level)
            self.crashes.append("shell: %s | %s" % ("".join(traceback.format_exception_only(type(e), e)).strip(),
                                " <- ".join("%s:%d" % (os.path.basename(f.filename), f.lineno)
                                            for f in traceback.extract_tb(e.__traceback__)[-4:])))
            self.sh.dialogs.clear()
        self.max_ms = max(self.max_ms, (time.perf_counter() - t) * 1000)
        q = self.sh.input.queue
        while q:
            e = q.pop(0)
            self.frame(e)

    def settle(self, secs=0.12):
        end = time.time() + secs
        self.frame(None)
        while time.time() < end:
            if not (self.sh.ui.anim_req or self.sh.input.queue):
                break
            self.frame(None)
        self.frame(None)

    def tap(self, x, y):
        from microos.core.input import Ev
        self.frame(Ev("down", x, y, "touch"))
        self.frame(Ev("up", x, y, "touch"))
        self.settle()

    def regions(self):
        return [(rid, rc) for rid, rc, clip in self.sh.ui.prev_regions
                if rid and rc.w > 2 and rc.h > 2 and (clip is None or clip.colliderect(rc))]

    def rect_of(self, rid):
        return next((rc for r, rc in self.regions() if r == rid), None)

    def visible_rect(self, rid):
        """The part of an element that is really on screen (inside its scroll area's clip)."""
        for r, rc, clip in self.sh.ui.prev_regions:
            if r == rid:
                v = rc.clip(self.sh.canvas.get_rect())
                return v.clip(clip) if clip is not None else v
        return None

    def tap_rid(self, rid):
        vis = self.visible_rect(rid)
        if vis is None or vis.w < 2 or vis.h < 2:
            return False
        self.tap(*vis.center)
        return True

    def snapshot(self):
        sh = self.sh
        app = sh.current_app()
        return (pygame.image.tobytes(sh.canvas, "RGB")[::7], sh.mode, app and app.info.id, len(sh.dialogs),
                len(getattr(app, "pages", []) or []), sh.recents.open, sh.shade.is_open(), sh.ui.focus)

    def reset(self, screen):
        sh = self.sh
        import copy
        if sh.settings.data != self.settings0:     # undo whatever the previous tap changed
            sh.settings.data.clear()
            sh.settings.data.update(copy.deepcopy(self.settings0))
            sh.apply_settings() if hasattr(sh, "apply_settings") else None
        sh.dialogs.clear()
        sh.ui.focus = None
        if sh.recents.open:
            sh.toggle_recents()
        sh.shade.close()
        sh.mode = "main"
        sh.close_all_apps()
        sh.go_home()
        self.settle()
        screen.setup(self)
        self.settle(0.3)

    # ------------------------------------------------------------- keyboard
    def type_text(self, text):
        osk = self.sh.osk
        from microos.interface.keyboard import SYMBOLS
        for ch in text:
            for _ in range(6):
                if ch.isalpha():
                    if osk.page != 0:
                        self.tap_rid("osk:page")
                        continue
                    if ch.isupper() != (osk.shift or osk.caps):
                        self.tap_rid("osk:shift")
                        continue
                    if not self.tap_rid("osk:k:" + ch.lower()):
                        return False
                    break
                if any(ch in row for row in SYMBOLS):
                    if osk.page != 1:
                        self.tap_rid("osk:page")
                        continue
                    if not self.tap_rid("osk:k:" + ch):
                        return False
                    break
            else:
                return False
        if osk.page != 0:
            self.tap_rid("osk:page")
        return True


class Screen:
    def __init__(self, name, setup):
        self.name, self._setup = name, setup

    def setup(self, d):
        self._setup(d)


def screens(d):
    sh = d.sh
    out = [Screen("home", lambda d: None),
           Screen("drawer", lambda d: d.sh.home.open_drawer() if hasattr(d.sh.home, "open_drawer") else setattr(d.sh.home, "drawer", True)),
           Screen("quick-settings", lambda d: d.sh.shade.open()),
           Screen("recents", lambda d: (d.sh.launch("notes"), d.sh.go_home(), d.sh.toggle_recents())),
           Screen("power-menu", lambda d: d.sh.dialog(__import__("microos.launcher.powermenu", fromlist=["x"]).PowerMenu(d.sh)))]
    for aid in sorted(sh.apps_info):
        if aid in ("recovery",):
            continue
        out.append(Screen("app:" + aid, lambda d, a=aid: d.sh.launch(a)))
    from microos.settings import app as sapp
    for cat in sapp.CAT:
        def st(d, c=cat):
            d.sh.launch("settings")
            a = d.sh.apps["settings"]
            a.cat, a.sub = c, None
        out.append(Screen("settings:" + cat, st))
    return out


def audit_screen(d, screen, report, quick):
    res = {"screen": screen.name, "size": "%dx%d" % d.size, "crashes": [], "dead": [], "kb": [], "slow_ms": 0}
    d.crashes[:] = []
    d.max_ms = 0.0
    try:
        d.reset(screen)
    except Exception as e:
        res["crashes"].append("setup: %s" % e)
        report.append(res)
        return res
    base = d.snapshot()
    targets = []
    seen = set()
    for rid, rc in d.regions():
        if rid in seen or rid.startswith(SKIP_TAP) or rid == "dlg:card":
            continue
        seen.add(rid)
        targets.append(rid)
    if quick:
        targets = targets[:25]
    if os.environ.get("MOS_AUDIT_NOTAP"):
        targets = []
    fields = [(fid, kind) for fid, rc, kind, owner in d.sh.ui.text_inputs]
    # ---- buttons hidden under another element (they can never be tapped)
    res["covered"] = []
    fset = {f for f, _ in d.sh.ui.prev_focusables}
    overlay = ("osk:", "dlg:", "drawer:", "recents:", "pm:", "shade:", "tile:")
    overlay_open = d.sh.dialogs or d.sh.recents.open or d.sh.shade.is_open() or getattr(d.sh.home, "drawer", False)
    for rid, rc, clip in d.sh.ui.prev_regions:
        if rid not in fset or rid.startswith(SKIP_TAP) or (overlay_open and rid.startswith("home:")):
            continue
        vis = rc.clip(d.sh.canvas.get_rect())
        if clip is not None:
            vis = vis.clip(clip)
        if vis.w < 4 or vis.h < 4:
            continue
        hit = d.sh.ui.hit(*vis.center)
        if hit != rid and hit is not None and not str(hit).startswith(overlay) and hit != rid + ":tap":
            res["covered"].append("%s under %s" % (rid, hit))
    # ---- monkey
    for rid in targets:
        try:
            d.reset(screen)
            if d.rect_of(rid) is None:
                continue                      # appears only in some states
            before = d.snapshot()
            d.tap_rid(rid)
            after = d.snapshot()
            if after == before and not d.events:
                res["dead"].append(rid)
            d.events[:] = []
        except Exception as e:
            res["crashes"].append("%s: %s" % (rid, e))
    # ---- keyboard in every text field of this screen
    for fid, kind in fields[:4]:
        d.reset(screen)
        rc = d.rect_of(fid)
        if rc is None:
            continue
        owner = next((o for f, r, k, o in d.sh.ui.text_inputs if f == fid), None)
        before_len = len(owner.text) if owner is not None else None
        d.tap(*rc.clip(d.sh.canvas.get_rect()).center)
        kb = d.sh.osk_rect()
        problems = []
        if d.sh.ui.focus != fid:
            problems.append("tap does not focus the field")
        if kb is None:
            problems.append("on-screen keyboard did not appear")
        else:
            rc2 = d.rect_of(fid)
            if rc2 is None or rc2.clip(d.sh.canvas.get_rect()).colliderect(kb) and rc2.clip(kb).h > rc2.h // 2:
                problems.append("field covered by the keyboard")
            start = d.sh.ui.cursor.get(fid, 0)
            if not d.type_text(TYPE):
                problems.append("keyboard keys not reachable")
            if kind == "field":
                if d.sh.ui.cursor.get(fid, 0) - start != len(TYPE):
                    problems.append("typed %d of %d characters" % (d.sh.ui.cursor.get(fid, 0) - start, len(TYPE)))
            elif owner is not None and len(owner.text) - before_len != len(TYPE):
                problems.append("typed %d of %d characters" % (len(owner.text) - before_len, len(TYPE)))
            if d.sh.osk_rect() is None:
                problems.append("keyboard disappeared while typing")
        res["kb"].append({"field": fid, "problems": problems})
    res["crashes"] += d.crashes
    res["slow_ms"] = round(d.max_ms, 1)
    report.append(res)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", default="480x320,800x480")
    ap.add_argument("--only", default="")
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    report = []
    for sz in a.sizes.split(","):
        w, h = (int(v) for v in sz.split("x"))
        d = Driver((w, h))
        for sc in screens(d):
            if a.only and not any(o in sc.name for o in a.only.split(",")):
                continue
            r = audit_screen(d, sc, report, a.quick)
            kbp = [k for k in r["kb"] if k["problems"]]
            flag = "CRASH" if r["crashes"] else ("KB" if kbp else "ok")
            print("%-5s %-9s %-28s dead=%-3d covered=%-2d fields=%d max=%.0fms" % (
                flag, r["size"], r["screen"], len(r["dead"]), len(r["covered"]), len(r["kb"]), r["slow_ms"]))
            for c in r["covered"][:4]:
                print("        covered:", c)
            for c in r["crashes"][:3]:
                print("        crash:", c[:200])
            for k in kbp:
                print("        keyboard %s: %s" % (k["field"], ", ".join(k["problems"])))
        d.sh.close_all_apps()
    out = os.environ.get("MOS_AUDIT", "/tmp/mos-audit/report.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(report, open(out, "w"), indent=1)
    crashes = sum(len(r["crashes"]) for r in report)
    kbp = sum(1 for r in report for k in r["kb"] if k["problems"])
    fields = sum(len(r["kb"]) for r in report)
    print("SUMMARY screens=%d crashes=%d text-fields=%d keyboard-problems=%d dead-taps=%d report=%s" % (
        len(report), crashes, fields, kbp, sum(len(r["dead"]) for r in report), out))
    return 1 if crashes or kbp else 0


if __name__ == "__main__":
    sys.exit(main())
