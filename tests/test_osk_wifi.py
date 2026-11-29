"""Wi-Fi password entry with ONLY the on-screen keyboard (touch, or mouse clicks).

For the Wi-Fi app and the first-boot wizard, at several screen sizes:
  * tap a secured network -> password dialog
  * the on-screen keyboard is visible and drawn ABOVE the dialog
  * every key tap reaches the keyboard (not the dialog's backdrop) and the field keeps focus
  * the dialog's field and buttons are not covered by the keyboard
  * type a password with upper/lower case, digits, symbols, space, backspace, then Enter
  * NetworkManager connect() receives exactly that password
Also with a mouse instead of touch while a 'keyboard' device is present (many wireless
mouse receivers report keyboard keys).
NetworkManager itself is replaced by a stand-in: real radios are not available here.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import make_shell, Script  # noqa

results = []
PASSWORD = "Ab3$ kZ9!x"        # typed as ... then one wrong char + Backspace
SIZES = [(320, 240), (480, 320), (320, 480), (800, 480), (1920, 1080)]


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (("   [%s]" % (detail,)) if detail != "" and not cond else ""))


def fake_network(calls):
    from microos.network import wifi
    from microos.core import util
    from microos.hardware import info
    nets = [{"ssid": "HomeNet", "signal": 80, "security": "WPA2", "active": False, "bssid": "", "freq": "2437"},
            {"ssid": "Cafe", "signal": 40, "security": "", "active": False, "bssid": "", "freq": "2412"}]
    wifi.scan = lambda rescan=True: list(nets)
    wifi.status = lambda: {"enabled": True, "ssid": None, "ip": None, "signal": 0}
    wifi.saved = lambda: []
    wifi.connect = lambda ssid, password="": (calls.append((ssid, password)), (True, "connected"))[1]
    real_have = util.have
    util.have = lambda name: True if name == "nmcli" else real_have(name)
    info.wifi_present = lambda: True


def run(size, where, src):
    from microos.core.input import Ev
    calls = []
    over = {} if where == "app" else {"setup.done": False}
    sh, home = make_shell(size, settings_over=over)
    fake_network(calls)
    if src == "mouse":
        sh.input.kinds_present = lambda: {"mouse", "keyboard"}
    tag = "%s %dx%d %s" % (where, size[0], size[1], src)
    st = {"plan": list(PASSWORD[:4]) + ["q", "BKSP"] + list(PASSWORD[4:]) + ["ENTER"], "bad": []}

    def rect_of(s, rid):
        return next((rc for r, rc, _ in s.ui.prev_regions if r == rid), None)

    def click(x, y):
        return [("ev", Ev("down", x, y, src)), ("ev", Ev("up", x, y, src)), ("wait", 0.03)]

    def tap_rid(s, rid):
        r = rect_of(s, rid)
        if r is None:
            st["bad"].append("missing " + rid)
            return []
        x, y = r.center
        hit = s.ui.hit(x, y)
        if hit != rid:
            st["bad"].append("%s covered by %s" % (rid, hit))
        return click(x, y)

    def open_dialog(s):
        if where == "app":
            s.launch("wifi")
        else:
            w = s.wizard
            w.page = w.PAGES.index("wifi") if hasattr(w, "page") else None

    def tap_network(s):
        if where == "app":
            rid = next((r for r, rc, _ in s.ui.prev_regions if r.startswith("wifi:form:row") and "HomeNet" in str(r)), None)
            # Form rows are numbered; find the row whose rect contains the HomeNet label by order
            rows = [r for r, rc, _ in s.ui.prev_regions if r.startswith("wifi:form:row")]
            rid = rid or (rows[1] if len(rows) > 1 else None)       # row 0 = "Use Wi-Fi", row 1 = first network
        else:
            rid = "wiz:n:0"
        st["script"].steps[0:0] = tap_rid(s, rid) + [("wait", 0.2)] if rid else []
        if not rid:
            st["bad"].append("network row not found")

    def dialog_ok(s):
        names = [type(d).__name__ for d in s.dialogs]
        check("[%s] password dialog opened" % tag, "Prompt" in names, names)
        st["script"].steps[0:0] = tap_rid(s, "dlg:field") + [("wait", 0.1)]

    def kb_rect(s):
        return rect_of(s, "osk:bg")

    def layout_ok(s):
        kr = kb_rect(s)
        check("[%s] on-screen keyboard appears for the password field" % tag, s.osk_visible() and kr is not None)
        if kr is None:
            return
        for rid in ("dlg:field", "dlg:ok", "dlg:cancel"):
            r = rect_of(s, rid)
            check("[%s] %s visible above the keyboard" % (tag, rid.split(":")[1]), r is not None and not r.colliderect(kr)
                  and r.top >= 0, (r, kr))

    def type_next(s):
        osk = s.osk
        if not st["plan"]:
            return
        st["taps"] = st.get("taps", 0) + 1
        if st["taps"] > 60:                # keys are not working: give up instead of looping
            st["bad"].append("gave up typing at %r (keys have no effect)" % st["plan"][0])
            st["plan"] = []
            return
        ch = st["plan"][0]
        from microos.interface.keyboard import SYMBOLS, SYMBOLS2
        steps = []
        if ch == "BKSP":
            steps = tap_rid(s, "osk:bksp")
        elif ch == "ENTER":
            steps = tap_rid(s, "osk:enter")
        elif ch == " ":
            steps = tap_rid(s, "osk:space")
        elif ch.isalpha() and ch.isascii():
            if osk.page != 0:
                steps = tap_rid(s, "osk:page")
            elif ch.isupper() != (osk.shift or osk.caps):
                steps = tap_rid(s, "osk:shift")
            else:
                steps = tap_rid(s, "osk:k:" + ch.lower())
        elif any(ch in row for row in SYMBOLS):
            steps = tap_rid(s, "osk:page") if osk.page != 1 else tap_rid(s, "osk:k:" + ch)
        elif any(ch in row for row in SYMBOLS2):
            if osk.page == 0:
                steps = tap_rid(s, "osk:page")
            elif osk.page == 1:
                steps = tap_rid(s, "osk:shift")
            else:
                steps = tap_rid(s, "osk:k:" + ch)
        else:
            st["bad"].append("cannot type %r" % ch)
        if steps and (ch in ("BKSP", "ENTER", " ") or steps[-3:] and "osk:k:" in str(st.get("last_rid", ""))):
            pass
        # was this a real key press for ch (not a page/shift change)?
        pressed_char = ch in ("BKSP", "ENTER", " ") or (
            (ch.isalpha() and osk.page == 0 and ch.isupper() == (osk.shift or osk.caps)) or
            (any(ch in row for row in SYMBOLS) and osk.page == 1) or (any(ch in row for row in SYMBOLS2) and osk.page == 2))
        if pressed_char:
            st["plan"].pop(0)
            if ch != "ENTER":
                st.setdefault("after", []).append(ch)
        follow = [("call", type_next)] if st["plan"] else []
        check_focus = [] if ch == "ENTER" else [("call", lambda s2: st["bad"].append("keyboard vanished after %r" % ch)
                                                  if not s2.osk_visible() else None)]
        st["script"].steps[0:0] = steps + [("wait", 0.05)] + check_focus + follow
        if ch == "q" and pressed_char:
            pass

    def done(s):
        check("[%s] every key tap reached the keyboard, keyboard stayed open" % tag, not st["bad"], st["bad"][:4])
        check("[%s] connect() got exactly the typed password" % tag, calls == [("HomeNet", PASSWORD)], calls)
        check("[%s] dialog closed after Enter" % tag, not s.dialogs)

    steps = [("until", lambda s: s.mode in ("lock", "wizard"), 10)]
    if where == "app":
        steps += [("call", lambda s: s.unlock()), ("call", open_dialog), ("wait", 0.8)]
    else:
        steps += [("call", lambda s: setattr(s.wizard, "i", s.wizard.PAGES.index("wifi")) or None), ("wait", 0.8)]
    def listed(s):
        s.frame(None)
        return any(r == ("wiz:n:0" if where == "wizard" else "wifi:form:row:3") for r, _, _ in s.ui.prev_regions)
    steps += [("until", listed, 10), ("call", tap_network), ("call", dialog_ok), ("call", layout_ok),
              ("shot", "osk_%s_%dx%d_%s" % (where, size[0], size[1], src)), ("call", type_next)]
    tail = [("wait", 0.4), ("call", done), ("call", lambda s: s.close_all_apps())]
    st["script"] = Script(steps + tail, os.environ.get("MOS_SHOTS", "/tmp/mos-shots/osk"))
    crashes = []
    orig = sh._crash
    sh._crash = lambda a, e: (crashes.append((a, e)), orig(a, e))
    sh.run(st["script"])
    check("[%s] no crash" % tag, not crashes, crashes)


if __name__ == "__main__":
    only = sys.argv[1:]
    for where in ("app", "wizard"):
        for size in SIZES:
            run(size, where, "touch")
    run((800, 480), "app", "mouse")
    run((1920, 1080), "wizard", "mouse")
    failed = [n for n, ok in results if not ok]
    print("%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    sys.exit(1 if failed else 0)
