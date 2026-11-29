"""Universal input compatibility layer (Part 8).

Turns touch, mouse, keyboard, gamepad and power-button input from either
evdev (device) or SDL (simulator window) into one stream of *logical* UI
events, already transformed for the current rotation and touch
calibration.  Touch and mouse can be used at the same time.

Event types (Ev.type):
  down / move / up   primary pointer  (x, y, src='touch'|'mouse')
  hover              mouse moved without a button pressed
  rclick             right mouse click (context menu)
  wheel              dy (+ = scroll content up / towards the top), dx
  cancel             multi-touch began: abandon the current pointer gesture
  pinch              scale (relative to the previous pinch event), x, y
  key                key name, char, mods(set)
  power              'short' | 'long'
  devices            input devices were plugged / unplugged
"""
import time

import pygame

from . import keymap, log
from ..rotation import transform
from ..mouse.pointer import Pointer

L = log.get("input")
DEBUG = bool(__import__("os").environ.get("MOS_INPUT_DEBUG"))


class Ev:
    __slots__ = ("type", "x", "y", "src", "key", "char", "mods", "dx", "dy", "scale", "t")

    def __init__(self, type, x=0, y=0, src="", key="", char="", mods=(), dx=0, dy=0, scale=1.0):
        self.type, self.x, self.y, self.src = type, x, y, src
        self.key, self.char, self.mods = key, char, frozenset(mods)
        self.dx, self.dy, self.scale = dx, dy, scale
        self.t = time.monotonic()

    def __repr__(self):
        return "Ev(%s %s,%s %s %s)" % (self.type, self.x, self.y, self.src, self.key)


class InputManager:
    def __init__(self, settings, backend):
        self.settings = settings
        self.backend = backend
        self.phys = backend.size
        self.rotation = 0
        self.logical = backend.size
        self.queue = []
        self.pointer = Pointer(settings)
        self.mods = set()
        self.caps = False
        self.touch_active = False
        self.multitouch = False
        self.pinch_d = None
        self.mouse_down = False
        self.last_touch_time = 0.0
        self.last_keyboard_time = 0.0
        self.power_down_at = None
        self.raw_touch_hook = None  # calibration screen receives raw normalised points
        self.evdev = None
        self.use_sdl = not backend.name.startswith("fb") and backend.name != "headless"
        if backend.name == "fb" or backend.name == "sdl-kmsdrm":
            from ..touch.evdev_source import EvdevSource
            self.evdev = EvdevSource()
            self.use_sdl = False
        self.gamepad_axes = {}

    # ---- configuration --------------------------------------------------
    def set_geometry(self, phys, rotation):
        self.phys = phys
        self.rotation = transform.norm(rotation)
        self.logical = transform.logical_size(phys, self.rotation)
        self.pointer.clamp(self.logical)

    def kinds_present(self):
        if self.evdev:
            return self.evdev.kinds_present()
        return {"mouse", "keyboard"} if self.use_sdl else set()

    def post(self, ev):
        self.queue.append(ev)

    def wake(self):
        """Interrupt a blocking poll() from any thread (thread-safe)."""
        if self.evdev:
            self.evdev.wake()
        elif self.use_sdl:
            try:
                pygame.event.post(pygame.event.Event(pygame.USEREVENT))
            except pygame.error:
                pass

    # ---- main poll ---------------------------------------------------------
    def poll(self, timeout):
        """Block up to timeout seconds; return a list of Ev."""
        if self.queue:
            timeout = 0
        if DEBUG and time.monotonic() - getattr(self, "_hb", 0) > 30:
            self._hb = time.monotonic()
            L.info("input loop alive, devices: %s", self.evdev.describe() if self.evdev else "sdl")
        if self.evdev:
            for raw in self.evdev.read(timeout):
                if DEBUG:
                    L.info("raw input %s", raw)
                self._raw(raw)
            if not self.use_sdl:
                pygame.event.pump()
                for e in pygame.event.get():
                    if e.type == pygame.USEREVENT:
                        pass
        elif self.use_sdl:
            e = pygame.event.wait(int(timeout * 1000)) if timeout > 0 else pygame.event.poll()
            evs = [e] + pygame.event.get()
            for e in evs:
                self._sdl(e)
        else:
            pygame.event.pump()
            for e in pygame.event.get():
                pass
            if not self.queue and timeout:
                time.sleep(min(timeout, 0.05))
        self._check_power_long()
        out, self.queue = self.queue, []
        if DEBUG and out:
            L.info("events %s", out)
        return out

    # ---- touch helpers ----------------------------------------------------
    def _touch_to_logical(self, nx, ny):
        s = self.settings
        nx, ny = transform.compose_touch(nx, ny, s["touch.swap_xy"], s["touch.invert_x"],
                                         s["touch.invert_y"], s["touch.calibration"])
        pw, ph = self.phys
        px, py = nx * (pw - 1), ny * (ph - 1)
        if s["touch.follow_rotation"]:
            x, y = transform.phys_to_logical(px, py, self.phys, self.rotation)
        else:
            x, y = px * self.logical[0] / pw, py * self.logical[1] / ph
        return int(x), int(y)

    def _touch_contacts(self, contacts):
        self.last_touch_time = time.monotonic()
        self.pointer.hide()
        if self.raw_touch_hook:
            s = self.settings
            if contacts:
                nx, ny = transform.compose_touch(contacts[0][1], contacts[0][2], s["touch.swap_xy"],
                                                 s["touch.invert_x"], s["touch.invert_y"], None)
                self.raw_touch_hook("move" if self.touch_active else "down", nx, ny)
                self.touch_active = True
            elif self.touch_active:
                self.raw_touch_hook("up", 0, 0)
                self.touch_active = False
            return
        if len(contacts) >= 2:
            (_, ax, ay), (_, bx, by) = contacts[0], contacts[1]
            a = self._touch_to_logical(ax, ay)
            b = self._touch_to_logical(bx, by)
            d = max(1.0, ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)
            if not self.multitouch:
                self.multitouch = True
                self.post(Ev("cancel"))
                self.pinch_d = d
            else:
                self.post(Ev("pinch", (a[0] + b[0]) // 2, (a[1] + b[1]) // 2, "touch", scale=d / self.pinch_d))
                self.pinch_d = d
            return
        if self.multitouch:
            if not contacts:
                self.multitouch = False
                self.touch_active = False
            return
        if contacts:
            x, y = self._touch_to_logical(contacts[0][1], contacts[0][2])
            self.post(Ev("move" if self.touch_active else "down", x, y, "touch"))
            self.touch_active = True
            self._last_touch_xy = (x, y)
        elif self.touch_active:
            x, y = getattr(self, "_last_touch_xy", (0, 0))
            self.post(Ev("up", x, y, "touch"))
            self.touch_active = False

    # ---- evdev -------------------------------------------------------------
    def _raw(self, raw):
        kind = raw[0]
        if kind == "touch":
            self._touch_contacts(raw[1])
        elif kind == "rel":
            self.pointer.move_rel(raw[1], raw[2], self.logical)
            x, y = self.pointer.pos
            self.post(Ev("move" if self.mouse_down else "hover", x, y, "mouse"))
        elif kind == "abs":
            x, y = self._touch_to_logical(raw[1], raw[2])
            self.pointer.set(x, y)
            self.post(Ev("move" if self.mouse_down else "hover", x, y, "mouse"))
        elif kind == "btn":
            self._mouse_button(raw[1], raw[2])
        elif kind == "wheel":
            sign = -1 if self.settings["mouse.natural_scroll"] else 1
            x, y = self.pointer.pos
            self.post(Ev("wheel", x, y, "mouse", dy=raw[1] * sign, dx=raw[2] * sign))
        elif kind == "key":
            self._evdev_key(raw[1], raw[2], raw[3])
        elif kind == "hat":
            axis, v = raw[1], raw[2]
            if v:
                key = {("x", -1): "left", ("x", 1): "right", ("y", -1): "up", ("y", 1): "down"}[(axis, 1 if v > 0 else -1)]
                self.post(Ev("key", key=key))
        elif kind == "devices":
            self.post(Ev("devices"))

    def _mouse_button(self, name, pressed):
        if self.settings["mouse.left_handed"]:
            name = {"left": "right", "right": "left"}.get(name, name)
        if pressed:
            # a pointer click counts like a touch for showing the on-screen keyboard: mouse-only
            # users must get it too (many wireless mouse receivers also report keyboard keys)
            self.last_touch_time = time.monotonic()
        self.pointer.show()
        x, y = self.pointer.pos
        if name == "left":
            self.mouse_down = pressed
            self.post(Ev("down" if pressed else "up", x, y, "mouse"))
        elif name == "right" and pressed:
            self.post(Ev("rclick", x, y, "mouse"))
        elif name == "middle" and pressed:
            self.post(Ev("key", key="esc"))

    def _evdev_key(self, code, value, kind):
        if kind == "power":
            if value == 1:
                self.power_down_at = time.monotonic()
            elif value == 0 and self.power_down_at is not None:
                held = time.monotonic() - self.power_down_at
                self.power_down_at = None
                self.post(Ev("power", key="long" if held >= 3 else "short"))
            return
        if kind == "gamepad":
            if value == 1:
                self.post(Ev("key", key=keymap.GAMEPAD[code]))
            return
        if code in keymap.SHIFT:
            (self.mods.add if value else self.mods.discard)("shift")
            return
        if code in keymap.CTRL:
            (self.mods.add if value else self.mods.discard)("ctrl")
            return
        if code in keymap.ALT:
            (self.mods.add if value else self.mods.discard)("alt")
            return
        if code == keymap.CAPS and value == 1:
            self.caps = not self.caps
            return
        if value == 0:
            return
        k = keymap.KEYS.get(code)
        if not k:
            return
        name, normal, shifted = k
        shift = "shift" in self.mods
        if len(name) == 1 and name.isalpha() and self.caps:
            shift = not shift
        ch = shifted if shift else normal
        if "ctrl" in self.mods or "alt" in self.mods:
            ch = ""
        self.last_keyboard_time = time.monotonic()
        self.post(Ev("key", key=name, char=ch, mods=self.mods))

    def _check_power_long(self):
        if self.power_down_at is not None and time.monotonic() - self.power_down_at >= 3:
            self.power_down_at = None
            self.post(Ev("power", key="long"))

    # ---- SDL (simulator window) -----------------------------------------
    def _sdl(self, e):
        if e.type == pygame.NOEVENT:
            return
        if e.type == pygame.QUIT:
            self.post(Ev("quit"))
        elif e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
            if getattr(e, "touch", False):
                return
            x, y = transform.phys_to_logical(e.pos[0], e.pos[1], self.phys, self.rotation)
            x, y = int(x), int(y)
            self.pointer.set(x, y)
            if e.type == pygame.MOUSEMOTION:
                self.post(Ev("move" if e.buttons[0] else "hover", x, y, "mouse"))
            elif e.button == 1:
                self.mouse_down = e.type == pygame.MOUSEBUTTONDOWN
                if self.mouse_down:
                    self.last_touch_time = time.monotonic()
                self.post(Ev("down" if self.mouse_down else "up", x, y, "mouse"))
            elif e.button == 3 and e.type == pygame.MOUSEBUTTONDOWN:
                self.post(Ev("rclick", x, y, "mouse"))
        elif e.type == pygame.MOUSEWHEEL:
            x, y = self.pointer.pos
            self.post(Ev("wheel", x, y, "mouse", dy=e.y, dx=e.x))
        elif e.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
            x, y = self._touch_to_logical(e.x, e.y)
            t = {pygame.FINGERDOWN: "down", pygame.FINGERMOTION: "move", pygame.FINGERUP: "up"}[e.type]
            self.last_touch_time = time.monotonic()
            self.post(Ev(t, x, y, "touch"))
        elif e.type == pygame.KEYDOWN:
            name = SDL_KEYS.get(e.key) or pygame.key.name(e.key)
            mods = set()
            if e.mod & pygame.KMOD_SHIFT:
                mods.add("shift")
            if e.mod & pygame.KMOD_CTRL:
                mods.add("ctrl")
            if e.mod & pygame.KMOD_ALT:
                mods.add("alt")
            ch = e.unicode if e.unicode and e.unicode.isprintable() else ""
            if name == "enter":
                ch = "\n"
            if mods & {"ctrl", "alt"}:
                ch = ""
            self.last_keyboard_time = time.monotonic()
            if name == "f12":
                self.post(Ev("power", key="short"))
                return
            self.post(Ev("key", key=name, char=ch, mods=mods))


SDL_KEYS = {
    pygame.K_RETURN: "enter", pygame.K_KP_ENTER: "enter", pygame.K_ESCAPE: "esc",
    pygame.K_BACKSPACE: "backspace", pygame.K_TAB: "tab", pygame.K_DELETE: "delete",
    pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left", pygame.K_RIGHT: "right",
    pygame.K_HOME: "home", pygame.K_END: "end", pygame.K_PAGEUP: "pageup", pygame.K_PAGEDOWN: "pagedown",
    pygame.K_SPACE: "space", pygame.K_LGUI: "super", pygame.K_RGUI: "super", pygame.K_F12: "f12",
}
