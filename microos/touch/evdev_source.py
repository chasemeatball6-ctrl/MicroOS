"""Raw Linux input (evdev) for touchscreens, mice, keyboards, gamepads and
power buttons (Part 8 / Part 19).

Produces device-level events which core/input.py turns into logical UI
events.  Devices are re-scanned every couple of seconds so USB hot-plug of
mice, keyboards and gamepads works without restarting MicroOS.
"""
import os
import select
import time

from ..core import log, keymap

L = log.get("evdev")

try:
    import evdev
    from evdev import ecodes as E
except ImportError:  # simulator without python-evdev
    evdev = None
    E = None


def classify(dev):
    caps = dev.capabilities()
    keys = set(caps.get(E.EV_KEY, []))
    abs_codes = {a[0] if isinstance(a, tuple) else a for a in caps.get(E.EV_ABS, [])}
    rel = set(caps.get(E.EV_REL, []))
    kinds = set()
    if E.ABS_MT_POSITION_X in abs_codes or (E.ABS_X in abs_codes and E.BTN_TOUCH in keys):
        kinds.add("touch")
    elif E.ABS_X in abs_codes and E.BTN_LEFT in keys:
        kinds.add("abspointer")
    if E.REL_X in rel and (E.BTN_LEFT in keys or E.BTN_MOUSE in keys):
        kinds.add("mouse")
    if E.KEY_A in keys and E.KEY_Z in keys:
        kinds.add("keyboard")
    if E.BTN_SOUTH in keys or E.BTN_GAMEPAD in keys or E.BTN_JOYSTICK in keys:
        kinds.add("gamepad")
    if E.KEY_POWER in keys:
        kinds.add("power")
    if E.KEY_VOLUMEUP in keys:
        kinds.add("media")
    return kinds


class Device:
    def __init__(self, path):
        self.dev = evdev.InputDevice(path)
        self.path = path
        self.name = self.dev.name
        self.kinds = classify(self.dev)
        self.absinfo = {}
        for code, info in self.dev.capabilities(absinfo=True).get(E.EV_ABS, []):
            self.absinfo[code] = info
        # multitouch slot state
        self.slot = 0
        self.slots = {}
        self.pending = {}
        self.st_x = self.st_y = None
        self.st_touch = False
        self.rel = [0, 0]
        self.wheel = [0, 0]

    def norm(self, code, value):
        info = self.absinfo.get(code)
        if not info or info.max == info.min:
            return 0.0
        return (value - info.min) / float(info.max - info.min)


class EvdevSource:
    """Polls all input devices. ``read(timeout)`` returns a list of raw events:

    ('touch', [(id, nx, ny), ...])   current normalised contacts after a SYN
    ('rel', dx, dy)                  mouse motion
    ('btn', name, pressed)           mouse button left/right/middle
    ('wheel', dy, dx)
    ('abs', nx, ny)                  absolute pointer motion
    ('key', code, value, devkind)    keyboard / gamepad / power key (value 1 down, 0 up, 2 repeat)
    ('hat', axis, value)             gamepad d-pad as hat axes
    ('devices',)                     device list changed
    """

    def __init__(self):
        self.devices = {}
        self.last_scan = 0
        self.available = evdev is not None
        self._known = set()
        # self-pipe: wake() from any thread interrupts the select() below at once, so results of
        # background work (Wi-Fi scan, downloads, camera frames) show without waiting for a timeout
        self._rp, self._wp = os.pipe()
        os.set_blocking(self._rp, False)
        os.set_blocking(self._wp, False)
        self.scan()

    def wake(self):
        try:
            os.write(self._wp, b"x")
        except (BlockingIOError, OSError):
            pass            # pipe already full: a wake-up is pending anyway

    def _drain_wake(self):
        try:
            while os.read(self._rp, 512):
                pass
        except (BlockingIOError, OSError):
            pass

    def scan(self):
        self.last_scan = time.monotonic()
        if not self.available:
            return False
        try:
            paths = {"/dev/input/" + n for n in os.listdir("/dev/input") if n.startswith("event")}
        except OSError:
            paths = set()
        changed = False
        for p in list(self.devices):
            if p not in paths:
                self.devices.pop(p, None)
                changed = True
        for p in paths - set(self.devices):
            try:
                d = Device(p)
            except (OSError, PermissionError) as e:
                if p not in self._known:
                    L.warning("cannot open %s: %s", p, e)
                self._known.add(p)
                continue
            if d.kinds:
                self.devices[p] = d
                changed = True
                L.info("input %s: %s %s", p, d.name, sorted(d.kinds))
        return changed

    def kinds_present(self):
        s = set()
        for d in self.devices.values():
            s |= d.kinds
        return s

    def describe(self):
        return [(d.name, sorted(d.kinds), d.path) for d in self.devices.values()]

    def read(self, timeout):
        out = []
        if time.monotonic() - self.last_scan > 2.0:
            if self.scan():
                out.append(("devices",))
        fds = {d.dev.fd: d for d in self.devices.values()}
        wait = timeout if fds else min(timeout, 2.0)     # no devices: still rescan for hot-plug every 2 s
        try:
            r, _, _ = select.select(list(fds) + [self._rp], [], [], wait)
        except (OSError, ValueError):
            self.scan()
            return out
        if self._rp in r:
            self._drain_wake()
            r = [fd for fd in r if fd != self._rp]
        for fd in r:
            d = fds[fd]
            try:
                for ev in d.dev.read():
                    self._handle(d, ev, out)
            except (OSError, IOError):
                L.info("device removed: %s", d.name)
                self.devices.pop(d.path, None)
                out.append(("devices",))
        return out

    def _handle(self, d, ev, out):
        t, c, v = ev.type, ev.code, ev.value
        if t == E.EV_ABS:
            if "touch" in d.kinds:
                if c == E.ABS_MT_SLOT:
                    d.slot = v
                elif c == E.ABS_MT_TRACKING_ID:
                    if v < 0:
                        d.slots.pop(d.slot, None)
                    else:
                        d.slots[d.slot] = [v, d.slots.get(d.slot, [0, 0.0, 0.0])[1], d.slots.get(d.slot, [0, 0.0, 0.0])[2]]
                elif c == E.ABS_MT_POSITION_X:
                    s = d.slots.setdefault(d.slot, [d.slot, 0.0, 0.0])
                    s[1] = d.norm(c, v)
                elif c == E.ABS_MT_POSITION_Y:
                    s = d.slots.setdefault(d.slot, [d.slot, 0.0, 0.0])
                    s[2] = d.norm(c, v)
                elif c == E.ABS_X:
                    d.st_x = d.norm(c, v)
                elif c == E.ABS_Y:
                    d.st_y = d.norm(c, v)
            elif "abspointer" in d.kinds:
                if c == E.ABS_X:
                    d.st_x = d.norm(c, v)
                elif c == E.ABS_Y:
                    d.st_y = d.norm(c, v)
            if "gamepad" in d.kinds and c in (E.ABS_HAT0X, E.ABS_HAT0Y):
                out.append(("hat", "x" if c == E.ABS_HAT0X else "y", v))
        elif t == E.EV_REL:
            if c == E.REL_X:
                d.rel[0] += v
            elif c == E.REL_Y:
                d.rel[1] += v
            elif c == E.REL_WHEEL:
                d.wheel[0] += v
            elif c == E.REL_HWHEEL:
                d.wheel[1] += v
        elif t == E.EV_KEY:
            if c == E.BTN_TOUCH and "touch" in d.kinds:
                d.st_touch = bool(v)
                if not v and not any(True for _ in d.slots):
                    pass
            elif c in (E.BTN_LEFT, E.BTN_RIGHT, E.BTN_MIDDLE) and ("mouse" in d.kinds or "abspointer" in d.kinds):
                name = {E.BTN_LEFT: "left", E.BTN_RIGHT: "right", E.BTN_MIDDLE: "middle"}[c]
                if "abspointer" in d.kinds and d.st_x is not None:
                    out.append(("abs", d.st_x, d.st_y))
                out.append(("btn", name, v != 0))
            elif v in (0, 1, 2):
                kind = "gamepad" if c in keymap.GAMEPAD and "gamepad" in d.kinds else \
                    "power" if c == E.KEY_POWER else "keyboard"
                out.append(("key", c, v, kind))
        elif t == E.EV_SYN and c == E.SYN_REPORT:
            if "touch" in d.kinds:
                has_mt = E.ABS_MT_POSITION_X in d.absinfo
                if has_mt:
                    contacts = [(s[0], s[1], s[2]) for k, s in sorted(d.slots.items())]
                else:
                    contacts = [(0, d.st_x or 0.0, d.st_y or 0.0)] if d.st_touch else []
                out.append(("touch", contacts))
            if d.rel[0] or d.rel[1]:
                out.append(("rel", d.rel[0], d.rel[1]))
                d.rel = [0, 0]
            if d.wheel[0] or d.wheel[1]:
                out.append(("wheel", d.wheel[0], d.wheel[1]))
                d.wheel = [0, 0]
            if "abspointer" in d.kinds and d.st_x is not None:
                out.append(("abs", d.st_x, d.st_y))
