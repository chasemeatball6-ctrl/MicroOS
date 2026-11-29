"""MicroOS immediate-mode UI toolkit.

Every frame the shell and the foreground app redraw themselves from their
state and ask the toolkit "was this clicked?".  Layout is therefore
recomputed from the current screen size on every frame, which is what makes
every app automatically adapt to resolution and rotation changes.

Gesture recognition (Part 8): tap, double tap, long press, drag, swipe with
velocity, kinetic scroll, mouse wheel, right-click context, pinch scale and
keyboard / gamepad focus navigation all live here so apps share one
consistent interaction model.

Rendering only happens when something changed (input, animation, timer),
which keeps CPU use low on the Raspberry Pi Zero 2 W.
"""
import math
import time

import pygame

from ..themes.palette import mix, on_color

SLOP_DP = 8


class Col:
    """Vertical layout cursor."""

    def __init__(self, rect, gap=0, pad=0):
        self.x = rect.x + pad
        self.y = rect.y + pad
        self.w = rect.w - 2 * pad
        self.gap = gap
        self.top = rect.y

    def next(self, h):
        r = pygame.Rect(self.x, self.y, self.w, h)
        self.y += h + self.gap
        return r

    def skip(self, h):
        self.y += h

    @property
    def used(self):
        return self.y - self.top


class UI:
    def __init__(self, text, icons, settings):
        self.text = text
        self.icons = icons
        self.settings = settings
        self.surf = None
        self.m = None
        self.t = None
        self.state = {}
        self.regions = []
        self.prev_regions = []
        from collections import OrderedDict
        self._alpha_cache = OrderedDict()
        self._alpha_bytes = 0
        self.flags = {}
        self.prev_flags = {}
        self.parents = {}
        self.prev_parents = {}
        self.scroll_stack = []
        self.clip_stack = []
        self.focusables = []
        self.prev_focusables = []
        self.nav_index = -1
        self.nav_mode = False
        self.focus = None          # text-input focus id
        self.focus_seen = False
        self.cursor = {}           # text cursor positions
        self.text_inputs = []
        self.reveal_pending = None # field to scroll into view once focused
        self._focus_begin = None
        self.now = time.monotonic()
        self.last_frame = self.now
        self.dt = 0.0
        self.anim_req = False
        self.tick_at = None
        # pointer state
        self.px = self.py = -10000
        self.src = "touch"
        self.down = False
        self.pressed = self.released = False
        self.press_x = self.press_y = 0
        self.press_t = 0.0
        self.moved = False
        self.dx = self.dy = 0
        self.drag_axis = None
        self.active = None
        self.hot = None
        self.long = False
        self.long_fired = False
        self.tapped = False
        self.double = False
        self.last_tap = (0.0, 0, 0)
        self.rclick = False
        self.wheel_x = self.wheel_y = 0
        self.pinch = 1.0
        self.keys = []
        self.vx = self.vy = 0.0
        self.samples = []
        self.ev = None
        self.consumed_keys = False

    # ------------------------------------------------------------------
    def configure(self, surf, metrics, theme):
        self.surf = surf
        self.m = metrics
        self.t = theme
        self.slop = metrics.dp(SLOP_DP)

    def dp(self, v):
        return self.m.dp(v)

    def sp(self, v):
        return self.m.sp(v)

    # ------------------------------------------------------------------
    def begin(self, ev):
        now = time.monotonic()
        self.dt = min(0.1, now - self.last_frame)
        self.last_frame = self.now = now
        self.ev = ev
        self.pressed = self.released = self.tapped = self.double = self.long = self.rclick = False
        self.dx = self.dy = 0
        self.wheel_x = self.wheel_y = 0
        self.pinch = 1.0
        self.keys = []
        self.consumed_keys = False
        self.anim_req = False
        self.tick_at = None
        self.regions = []
        self.flags = {}
        self.parents = {}
        self.focusables = []
        self.focus_seen = False
        self.text_inputs = []      # (id, rect, kind, owner) of text fields drawn this frame (tests, a11y)
        if ev is not None:
            self._apply(ev)
        self._focus_begin = self.focus
        # long press detection runs on every frame (timer ticks included)
        if self.down and not self.moved and not self.long_fired:
            lp = self.settings["touch.long_press_ms"] / 1000.0
            if now - self.press_t >= lp:
                self.long = True
                self.long_fired = True
            else:
                self.request_tick(self.press_t + lp)
        self.hot = self.hit(self.px, self.py)

    def _apply(self, ev):
        t = ev.type
        if t in ("down", "move", "up", "hover", "rclick"):
            if t == "move" and self.down:
                self.dx, self.dy = ev.x - self.px, ev.y - self.py
            self.px, self.py = ev.x, ev.y
            self.src = ev.src or self.src
        if t == "down":
            self.down = self.pressed = True
            self.press_x, self.press_y, self.press_t = ev.x, ev.y, self.now
            self.moved = False
            self.long_fired = False
            self.drag_axis = None
            self.active = self.hit(ev.x, ev.y)
            self.samples = [(self.now, ev.x, ev.y)]
            self.vx = self.vy = 0.0
            self.nav_mode = False
            if self.focus and self.active != self.focus and not str(self.active or "").startswith("osk"):
                self.focus = None
        elif t == "move" and self.down:
            self.samples.append((self.now, ev.x, ev.y))
            if len(self.samples) > 8:
                self.samples.pop(0)
            if not self.moved:
                ddx, ddy = ev.x - self.press_x, ev.y - self.press_y
                if abs(ddx) > self.slop or abs(ddy) > self.slop:
                    self.moved = True
                    self.drag_axis = "x" if abs(ddx) > abs(ddy) else "y"
                    self._capture_scroll()
        elif t == "up":
            if self.down:
                self.released = True
                self.down = False
                self._velocity()
                if not self.moved and not self.long_fired:
                    self.tapped = True
                    lt, lx, ly = self.last_tap
                    if self.now - lt < self.settings["touch.double_tap_ms"] / 1000.0 and \
                            abs(lx - ev.x) < self.slop * 3 and abs(ly - ev.y) < self.slop * 3:
                        self.double = True
                        self.last_tap = (0.0, 0, 0)
                    else:
                        self.last_tap = (self.now, ev.x, ev.y)
        elif t == "rclick":
            self.rclick = True
            self.active = self.hit(ev.x, ev.y)
        elif t == "wheel":
            self.wheel_y, self.wheel_x = ev.dy, ev.dx
            self.px, self.py = ev.x, ev.y
        elif t == "cancel":
            self.down = False
            self.moved = True
            self.active = None
        elif t == "pinch":
            self.pinch = ev.scale
            self.px, self.py = ev.x, ev.y
        elif t == "key":
            self.keys.append(ev)
            self._nav_key(ev)

    def _velocity(self):
        if len(self.samples) >= 2:
            t0, x0, y0 = self.samples[0]
            for s in self.samples:
                if self.now - s[0] <= 0.1:
                    t0, x0, y0 = s
                    break
            t1, x1, y1 = self.samples[-1]
            dt = max(0.016, t1 - t0)
            self.vx = (x1 - x0) / dt
            self.vy = (y1 - y0) / dt
            if self.now - t1 > 0.08:   # finger stopped before lifting
                self.vx = self.vy = 0.0

    def _capture_scroll(self):
        """Hand the gesture to the nearest scroll container matching the drag axis."""
        aid = self.active
        if aid is None or self.prev_flags.get(aid, {}).get("drag"):
            return
        cur = aid
        seen = 0
        while cur is not None and seen < 20:
            f = self.prev_flags.get(cur, {})
            if f.get("scroll") == self.drag_axis or (f.get("scroll") == "xy"):
                self.active = cur
                return
            cur = self.prev_parents.get(cur)
            seen += 1

    def _nav_key(self, ev):
        if self.focus:   # text input consumes keys
            return
        k = ev.key
        n = len(self.prev_focusables)
        if k != "tab" and ev.mods & {"shift", "ctrl", "alt"}:
            return       # modified arrows are app shortcuts (e.g. Shift+Right = seek in Music)
        if k in ("tab", "down", "right", "up", "left") and n:
            back = k in ("up", "left") or (k == "tab" and "shift" in ev.mods)
            if not self.nav_mode:
                self.nav_mode = True
                if self.nav_index < 0 or self.nav_index >= n:
                    self.nav_index = 0 if not back else n - 1
                    return
            self.nav_index = (self.nav_index + (-1 if back else 1)) % n

    def end(self):
        self.prev_regions = self.regions
        self.prev_flags = self.flags
        self.prev_parents = self.parents
        self.prev_focusables = self.focusables
        if self.nav_mode and 0 <= self.nav_index < len(self.focusables):
            fid, r = self.focusables[self.nav_index]
            pygame.draw.rect(self.surf, self.t["accent"], r.inflate(4, 4), max(2, self.dp(2)), border_radius=self.dp(10))
        # a field that held focus but was not drawn this frame loses it (its screen is gone);
        # focus GIVEN during this frame (e.g. a Go button focusing an empty box) is kept until
        # the field draws on the next frame
        if self.focus and not self.focus_seen and self.focus == self._focus_begin:
            self.focus = None
        if self.released or (not self.down and self.ev is not None and self.ev.type == "cancel"):
            self.active = None

    # ------------------------------------------------------------------
    def hit(self, x, y):
        for rid, rect, clip in reversed(self.prev_regions):
            if rect.collidepoint(x, y) and (clip is None or clip.collidepoint(x, y)):
                return rid
        return None

    def region(self, rid, rect, drag=False, scroll=None, focusable=False):
        clip = self.clip_stack[-1] if self.clip_stack else None
        self.regions.append((rid, pygame.Rect(rect), clip))
        if drag or scroll:
            self.flags[rid] = {"drag": drag, "scroll": scroll}
        if self.scroll_stack:
            self.parents[rid] = self.scroll_stack[-1]
        if focusable:
            vis = rect if clip is None else pygame.Rect(rect).clip(clip)
            if vis.h > 4:
                self.focusables.append((rid, pygame.Rect(vis)))

    def blocker(self, rid, rect=None):
        """Swallow pointer input (modal scrims)."""
        self.region(rid, rect or self.surf.get_rect())

    def nav_focused(self, rid):
        return self.nav_mode and 0 <= self.nav_index < len(self.prev_focusables) and \
            self.prev_focusables[self.nav_index][0] == rid

    def nav_activate(self, rid):
        if self.nav_focused(rid):
            for k in self.keys:
                if k.key in ("enter", "space"):
                    self.keys.remove(k)
                    return True
        return False

    def is_hot(self, rid):
        return self.hot == rid and (self.src == "mouse" or self.down)

    def is_pressed(self, rid):
        return self.down and self.active == rid and not self.moved

    def clicked(self, rid, rect=None):
        if self.tapped and self.active == rid and self.hot == rid:
            return True
        return self.nav_activate(rid)

    def long_pressed(self, rid):
        return (self.long and self.active == rid) or (self.rclick and self.active == rid)

    def double_clicked(self, rid):
        return self.double and self.active == rid

    def dragging(self, rid):
        return self.active == rid and self.down and self.moved

    # ------------------------------------------------------------------
    def request_anim(self):
        self.anim_req = True

    def request_tick(self, at):
        if self.tick_at is None or at < self.tick_at:
            self.tick_at = at

    def anim(self, key, target, speed=14.0):
        """Exponential approach animation; returns current value."""
        if not self.settings["anim.enabled"]:
            self.state[key] = target
            return target
        cur = self.state.get(key, target)
        speed *= float(self.settings["anim.speed"] or 1.0)
        nv = cur + (target - cur) * min(1.0, self.dt * speed)
        if abs(nv - target) < 0.004 * max(1.0, abs(target)):
            nv = target
        else:
            self.request_anim()
        self.state[key] = nv
        return nv

    def set_anim(self, key, value):
        self.state[key] = value

    # ------------------------------------------------------------------
    # clipping & scrolling
    def push_clip(self, rect):
        r = pygame.Rect(rect)
        if self.clip_stack:
            r = r.clip(self.clip_stack[-1])
        self.clip_stack.append(r)
        self.surf.set_clip(r)

    def pop_clip(self):
        self.clip_stack.pop()
        self.surf.set_clip(self.clip_stack[-1] if self.clip_stack else None)

    def scroll_begin(self, sid, rect, content=None, axis="y"):
        st = self.state.setdefault(sid, {"off": 0.0, "vel": 0.0, "content": 0, "touched": 0.0})
        if content is None:
            content = st["content"]
        self.region(sid, rect, scroll=axis)
        size = rect.h if axis == "y" else rect.w
        maxoff = max(0, content - size)
        if self.active == sid and self.down and self.moved:
            st["off"] -= self.dy if axis == "y" else self.dx
            st["vel"] = 0.0
            st["touched"] = self.now
        elif self.released and self.active == sid and self.moved:
            st["vel"] = -(self.vy if axis == "y" else self.vx)
        elif abs(st["vel"]) > 20 and self.settings["anim.enabled"]:
            st["off"] += st["vel"] * self.dt
            st["vel"] *= max(0.0, 1.0 - 4.0 * self.dt)
            st["touched"] = self.now
            self.request_anim()
        else:
            st["vel"] = 0.0
        wheel = self.wheel_y if axis == "y" else (self.wheel_x or self.wheel_y)
        if wheel and rect.collidepoint(self.px, self.py) and self._innermost_scroll(sid):
            st["off"] -= wheel * self.dp(56)
            st["touched"] = self.now
        # keyboard paging when this is the main scroll and nothing else has focus
        for k in list(self.keys):
            if k.key in ("pagedown", "pageup") and not self.focus and not self.scroll_stack:
                st["off"] += (size * 0.85) * (1 if k.key == "pagedown" else -1)
                self.keys.remove(k)
        # keep keyboard-focused item visible
        if st["off"] < 0 or st["off"] > maxoff:
            st["vel"] = 0.0
        st["off"] = min(max(st["off"], 0.0), float(maxoff))
        st["rect"] = pygame.Rect(rect)
        st["axis"] = axis
        self.scroll_stack.append(sid)
        self.push_clip(rect)
        return int(st["off"])

    def _innermost_scroll(self, sid):
        cur = self.hot
        while cur is not None:
            f = self.prev_flags.get(cur, {})
            if f.get("scroll"):
                return cur == sid
            cur = self.prev_parents.get(cur)
        return True

    def scroll_end(self, sid, content=None):
        self.pop_clip()
        self.scroll_stack.pop()
        st = self.state[sid]
        if content is not None:
            st["content"] = content
        rect, axis = st["rect"], st["axis"]
        size = rect.h if axis == "y" else rect.w
        total = st["content"]
        if total > size and (self.now - st["touched"] < 1.0 or self.src == "mouse"):
            frac = size / float(total)
            pos = st["off"] / float(max(1, total - size))
            th = self.dp(3)
            col = mix(self.t["text2"], self.t["bg"], 0.3)
            if axis == "y":
                bh = max(self.dp(24), int(rect.h * frac))
                y = rect.y + int((rect.h - bh) * pos)
                pygame.draw.rect(self.surf, col, (rect.right - th - 2, y, th, bh), border_radius=th)
            else:
                bw = max(self.dp(24), int(rect.w * frac))
                x = rect.x + int((rect.w - bw) * pos)
                pygame.draw.rect(self.surf, col, (x, rect.bottom - th - 2, bw, th), border_radius=th)
            if self.now - st["touched"] < 1.0:
                self.request_tick(st["touched"] + 1.05)

    def scroll_to(self, sid, off):
        st = self.state.setdefault(sid, {"off": 0.0, "vel": 0.0, "content": 0, "touched": 0.0})
        st["off"] = float(off)
        st["vel"] = 0.0

    def ensure_visible(self, rid, r):
        """Scroll the innermost scroll area so rect r (a focused field) is fully visible - e.g.
        above the on-screen keyboard, which shrinks the app's area when it opens."""
        if not self.scroll_stack:
            self.reveal_pending = None
            return
        st = self.state.get(self.scroll_stack[-1])
        view = st.get("rect") if st else None
        if view is None:
            return
        m = self.dp(8)
        if r.bottom > view.bottom - m:
            st["off"] += r.bottom - view.bottom + m
            st["vel"] = 0.0
            self.request_anim()
        elif r.top < view.top:
            st["off"] -= view.top - r.top + m
            st["vel"] = 0.0
            self.request_anim()
        else:
            self.reveal_pending = None      # visible: done

    def scroll_reset(self, sid):
        if sid in self.scroll_stack:
            # this scroll area is being drawn right now (e.g. a row inside it switched the page):
            # dropping its state would break the matching scroll_end - just go back to the top
            st = self.state.get(sid)
            if st is not None:
                st["off"] = 0.0
                st["vel"] = 0.0
            return
        self.state.pop(sid, None)

    # ------------------------------------------------------------------
    # drawing primitives
    def rect(self, r, color, radius=0, width=0):
        if len(color) == 4 and color[3] < 255:
            # translucent shapes are pre-rendered once and reused (they are drawn every frame)
            w, h = max(1, int(r[2])), max(1, int(r[3]))
            key = (w, h, tuple(color), radius, width)
            s = self._alpha_cache.get(key)
            if s is None:
                s = pygame.Surface((w, h), pygame.SRCALPHA)
                pygame.draw.rect(s, color, (0, 0, w, h), width, border_radius=radius)
                self._alpha_cache[key] = s
                self._alpha_bytes += w * h * 4
                while self._alpha_bytes > 8 * 1024 * 1024 and len(self._alpha_cache) > 1:   # 512 MB Pi
                    old_key = next(iter(self._alpha_cache))
                    self._alpha_bytes -= old_key[0] * old_key[1] * 4
                    del self._alpha_cache[old_key]
            else:
                self._alpha_cache.move_to_end(key)
            self.surf.blit(s, (r[0], r[1]))
        else:
            pygame.draw.rect(self.surf, color[:3], r, width, border_radius=radius)

    def label(self, s, x, y, size=14, color=None, bold=False, mono=False, anchor="tl", maxw=None):
        size_px = self.sp(size)
        color = color or self.t["text"]
        if maxw:
            s = self.text.ellipsize(s, size_px, maxw, bold, mono)
        img = self.text.render(s, size_px, color, bold, mono)
        r = img.get_rect()
        setattr(r, {"tl": "topleft", "c": "center", "tr": "topright", "ml": "midleft", "mr": "midright",
                    "mt": "midtop", "mb": "midbottom", "bl": "bottomleft", "br": "bottomright"}[anchor], (x, y))
        self.surf.blit(img, r)
        return r

    def paragraph(self, s, rect, size=13, color=None, bold=False, mono=False, line_gap=2, max_lines=None):
        size_px = self.sp(size)
        color = color or self.t["text"]
        lines = self.text.wrap(s, size_px, rect.w, bold, mono, max_lines)
        lh = self.text.height(size_px, bold, mono) + line_gap
        y = rect.y
        for ln in lines:
            if y + lh > rect.bottom + lh and rect.h > 0:
                break
            self.surf.blit(self.text.render(ln, size_px, color, bold, mono), (rect.x, y))
            y += lh
        return y - rect.y

    def text_height(self, s, width, size=13, bold=False, mono=False, line_gap=2):
        size_px = self.sp(size)
        n = len(self.text.wrap(s, size_px, width, bold, mono))
        return n * (self.text.height(size_px, bold, mono) + line_gap)

    def icon(self, name, center, size_dp=22, color=None, stroke=2.0):
        px = self.dp(size_dp)
        img = self.icons.glyph(name, px, color or self.t["text"], stroke)
        r = img.get_rect(center=center)
        self.surf.blit(img, r)
        return r

    # ------------------------------------------------------------------
    # widgets
    def button(self, bid, r, label="", style="filled", icon=None, enabled=True, color=None):
        r = pygame.Rect(r)
        if enabled:
            self.region(bid, r, focusable=True)
        t = self.t
        base = color or t["accent"]
        if style == "filled":
            bg, fg = base, on_color(base)
        elif style == "tonal":
            bg, fg = mix(base, t["surface2"], 0.78), (base if t.dark else mix(base, (0, 0, 0), 0.25))
        elif style == "danger":
            bg, fg = t["danger"], (255, 255, 255)
        elif style == "outline":
            bg, fg = None, t["text"]
        else:  # text
            bg, fg = None, base
        if not enabled:
            bg = t["surface2"] if bg else None
            fg = t["text3"]
        pressed = self.is_pressed(bid)
        if bg:
            if pressed:
                bg = mix(bg, (0, 0, 0) if t.dark else (255, 255, 255), 0.2)
            elif self.is_hot(bid):
                bg = mix(bg, (255, 255, 255), 0.08)
            pygame.draw.rect(self.surf, bg, r, border_radius=min(r.h // 2, self.dp(22)))
        elif pressed or self.is_hot(bid):
            pygame.draw.rect(self.surf, t["surface2"], r, border_radius=min(r.h // 2, self.dp(22)))
        if style == "outline":
            pygame.draw.rect(self.surf, t["divider"], r, max(1, self.dp(1)), border_radius=min(r.h // 2, self.dp(22)))
        size = 14 if r.h >= self.dp(36) else 12
        if icon and label:
            tw = self.text.width(label, self.sp(size), True)
            isz = self.dp(18)
            total = isz + self.dp(6) + tw
            x0 = r.centerx - total // 2
            self.icon(icon, (x0 + isz // 2, r.centery), 18, fg)
            self.label(label, x0 + isz + self.dp(6), r.centery, size, fg, True, anchor="ml", maxw=r.w - isz - self.dp(10))
        elif icon:
            self.icon(icon, r.center, min(22, int(r.h / self.m.scale * 0.55)), fg)
        else:
            self.label(label, r.centerx, r.centery, size, fg, True, anchor="c", maxw=r.w - self.dp(12))
        return enabled and self.clicked(bid)

    def icon_button(self, bid, center, icon, size_dp=40, color=None, bg=None, enabled=True):
        s = self.dp(size_dp)
        r = pygame.Rect(0, 0, s, s)
        r.center = center
        if enabled:
            self.region(bid, r, focusable=True)
        if bg:
            pygame.draw.circle(self.surf, bg, r.center, s // 2)
        if self.is_pressed(bid) or self.is_hot(bid):
            pygame.draw.circle(self.surf, mix(self.t["surface3"], self.t["text"], 0.1), r.center, s // 2)
        self.icon(icon, r.center, size_dp * 0.55, color or (self.t["text"] if enabled else self.t["text3"]))
        return enabled and self.clicked(bid)

    def card(self, r, color=None, radius=14):
        pygame.draw.rect(self.surf, color or self.t["surface"], r, border_radius=self.dp(radius))

    def divider(self, x, y, w):
        pygame.draw.line(self.surf, self.t["divider"], (x, y), (x + w, y), 1)

    def section(self, r, label):
        self.label(label.upper(), r.x + self.dp(4), r.bottom - self.dp(4), 11, self.t["accent"], True, anchor="bl")

    def row(self, rid, r, title, subtitle=None, icon=None, icon_color=None, trailing=None, value=None,
            danger=False, enabled=True, app_icon=None):
        """Settings-style list row. trailing: 'chevron' | 'toggle' | 'check' | 'radio' | text | None.
        Returns True when clicked (for toggles, the caller flips the value)."""
        r = pygame.Rect(r)
        t = self.t
        if enabled:
            self.region(rid, r, focusable=True)
        if self.is_pressed(rid):
            pygame.draw.rect(self.surf, t["surface2"], r, border_radius=self.dp(10))
        elif self.is_hot(rid):
            pygame.draw.rect(self.surf, mix(t["surface2"], t["bg"], 0.5), r, border_radius=self.dp(10))
        x = r.x + self.dp(12)
        if app_icon is not None:
            sz = min(r.h - self.dp(12), self.dp(36))
            self.surf.blit(app_icon if app_icon.get_width() == sz else pygame.transform.smoothscale(app_icon, (sz, sz)),
                           (x, r.centery - sz // 2))
            x += sz + self.dp(12)
        elif icon:
            c = icon_color or t["accent"]
            sz = self.dp(32)
            pygame.draw.circle(self.surf, mix(c, t["surface"], 0.78), (x + sz // 2, r.centery), sz // 2)
            self.icon(icon, (x + sz // 2, r.centery), 18, c)
            x += sz + self.dp(12)
        right = r.right - self.dp(12)
        tcol = t["danger"] if danger else (t["text"] if enabled else t["text3"])
        if trailing == "toggle":
            self._switch(pygame.Rect(right - self.dp(40), r.centery - self.dp(12), self.dp(40), self.dp(24)), bool(value), enabled)
            right -= self.dp(48)
        elif trailing == "chevron":
            self.icon("chevron", (right - self.dp(8), r.centery), 16, t["text3"])
            right -= self.dp(22)
        elif trailing == "check":
            if value:
                self.icon("check", (right - self.dp(10), r.centery), 20, t["accent"])
            right -= self.dp(26)
        elif trailing == "radio":
            cx = right - self.dp(10)
            pygame.draw.circle(self.surf, t["accent"] if value else t["text3"], (cx, r.centery), self.dp(9), max(2, self.dp(2)))
            if value:
                pygame.draw.circle(self.surf, t["accent"], (cx, r.centery), self.dp(5))
            right -= self.dp(26)
        elif isinstance(trailing, str) and trailing:
            tr = self.label(trailing, right, r.centery, 12, t["text2"], anchor="mr", maxw=int(r.w * 0.45))
            right = tr.x - self.dp(8)
        maxw = max(10, right - x)
        if subtitle:
            self.label(title, x, r.centery - self.dp(1), 14, tcol, anchor="bl", maxw=maxw)
            self.label(subtitle, x, r.centery + self.dp(1), 12, t["text2"], anchor="tl", maxw=maxw)
        else:
            self.label(title, x, r.centery, 14, tcol, anchor="ml", maxw=maxw)
        return enabled and self.clicked(rid)

    def _switch(self, r, on, enabled=True):
        t = self.t
        k = r.h - self.dp(6)
        track = t["accent"] if on else t["surface3"]
        if not enabled:
            track = mix(track, t["bg"], 0.5)
        pygame.draw.rect(self.surf, track, r, border_radius=r.h // 2)
        cx = r.right - r.h // 2 if on else r.x + r.h // 2
        pygame.draw.circle(self.surf, (255, 255, 255) if on or t.dark else (250, 250, 250), (cx, r.centery), k // 2)

    def toggle(self, tid, r, value, enabled=True):
        r = pygame.Rect(r)
        if enabled:
            self.region(tid, r, focusable=True)
        self._switch(r, value, enabled)
        if enabled and self.clicked(tid):
            return not value
        return value

    def slider(self, sid, r, value, enabled=True, icon=None):
        """Horizontal slider, value in 0..1."""
        r = pygame.Rect(r)
        t = self.t
        x0 = r.x
        if icon:
            self.icon(icon, (r.x + self.dp(12), r.centery), 18, t["text2"])
            x0 = r.x + self.dp(30)
        track = pygame.Rect(x0 + self.dp(10), r.centery - self.dp(3), r.right - x0 - self.dp(20), self.dp(6))
        hit = pygame.Rect(x0, r.y, r.right - x0, r.h)
        if enabled:
            self.region(sid, hit, drag=True, focusable=True)
        if enabled and self.active == sid and (self.down or self.released):
            value = (self.px - track.x) / float(max(1, track.w))
        if self.nav_focused(sid):
            for k in list(self.keys):
                if k.key in ("left", "right"):
                    pass
        value = min(1.0, max(0.0, value))
        pygame.draw.rect(self.surf, t["surface3"], track, border_radius=track.h // 2)
        fill = pygame.Rect(track.x, track.y, int(track.w * value), track.h)
        pygame.draw.rect(self.surf, t["accent"] if enabled else t["text3"], fill, border_radius=track.h // 2)
        kr = self.dp(10 if self.active == sid and self.down else 8)
        pygame.draw.circle(self.surf, t["accent"] if enabled else t["text3"], (fill.right, track.centery), kr)
        pygame.draw.circle(self.surf, (255, 255, 255), (fill.right, track.centery), max(2, kr - self.dp(3)))
        return value

    def segmented(self, sid, r, options, selected):
        """options: list of (value, label). Returns selected value."""
        r = pygame.Rect(r)
        t = self.t
        pygame.draw.rect(self.surf, t["surface2"], r, border_radius=r.h // 2)
        n = max(1, len(options))
        w = r.w / n
        for i, (val, lab) in enumerate(options):
            cr = pygame.Rect(int(r.x + i * w) + 2, r.y + 2, int(w) - 4, r.h - 4)
            rid = "%s:%s" % (sid, val)
            self.region(rid, cr, focusable=True)
            if val == selected:
                pygame.draw.rect(self.surf, t["accent"], cr, border_radius=cr.h // 2)
            elif self.is_hot(rid):
                pygame.draw.rect(self.surf, t["surface3"], cr, border_radius=cr.h // 2)
            self.label(str(lab), cr.centerx, cr.centery, 12, on_color(t["accent"]) if val == selected else t["text"],
                       val == selected, anchor="c", maxw=cr.w - 4)
            if self.clicked(rid):
                selected = val
        return selected

    def chip(self, cid, r, label, selected=False, icon=None):
        r = pygame.Rect(r)
        t = self.t
        self.region(cid, r, focusable=True)
        bg = t["accent_soft"] if selected else t["surface2"]
        if self.is_pressed(cid):
            bg = t["surface3"]
        pygame.draw.rect(self.surf, bg, r, border_radius=r.h // 2)
        if selected:
            pygame.draw.rect(self.surf, t["accent"], r, max(1, self.dp(1)), border_radius=r.h // 2)
        self.label(label, r.centerx, r.centery, 12, t["text"], selected, anchor="c", maxw=r.w - self.dp(8))
        return self.clicked(cid)

    def chip_width(self, label):
        return self.text.width(label, self.sp(12), True) + self.dp(24)

    def progress(self, r, frac, color=None):
        r = pygame.Rect(r)
        pygame.draw.rect(self.surf, self.t["surface3"], r, border_radius=r.h // 2)
        if frac is None:  # indeterminate
            w = r.w // 3
            x = r.x + int((math.sin(self.now * 3) * 0.5 + 0.5) * (r.w - w))
            pygame.draw.rect(self.surf, color or self.t["accent"], (x, r.y, w, r.h), border_radius=r.h // 2)
            self.request_anim()
        else:
            frac = min(1.0, max(0.0, frac))
            if frac > 0:
                pygame.draw.rect(self.surf, color or self.t["accent"], (r.x, r.y, max(r.h, int(r.w * frac)), r.h),
                                 border_radius=r.h // 2)

    def spinner(self, center, radius_dp=12, color=None):
        r = self.dp(radius_dp)
        a = self.now * 5.0
        rect = pygame.Rect(0, 0, 2 * r, 2 * r)
        rect.center = center
        pygame.draw.arc(self.surf, color or self.t["accent"], rect, a, a + 4.2, max(2, self.dp(3)))
        self.request_anim()

    def empty(self, r, icon, title, subtitle=""):
        cy = r.centery - self.dp(20)
        self.icon(icon, (r.centerx, cy), 44, self.t["text3"], 1.6)
        self.label(title, r.centerx, cy + self.dp(34), 15, self.t["text2"], True, anchor="c", maxw=r.w - self.dp(24))
        if subtitle:
            self.paragraph(subtitle, pygame.Rect(r.x + self.dp(24), cy + self.dp(48), r.w - self.dp(48), self.dp(60)),
                           12, self.t["text3"])

    # ------------------------------------------------------------------
    def text_field(self, fid, r, value, placeholder="", password=False, on_enter=None, mono=False, size=14):
        """Single line text input. Returns (value, submitted)."""
        r = pygame.Rect(r)
        t = self.t
        self.region(fid, r, focusable=True)
        self.text_inputs.append((fid, pygame.Rect(r), "field", None))
        if self.clicked(fid):
            self.focus = fid
            self.cursor[fid] = len(value)
            self.reveal_pending = fid
        focused = self.focus == fid
        if focused and self.reveal_pending == fid:
            self.ensure_visible(fid, r)
        if focused:
            self.focus_seen = True
        pygame.draw.rect(self.surf, t["surface2"], r, border_radius=self.dp(10))
        pygame.draw.rect(self.surf, t["accent"] if focused else t["divider"], r, max(1, self.dp(2) if focused else 1),
                         border_radius=self.dp(10))
        submitted = False
        cur = min(self.cursor.get(fid, len(value)), len(value))
        if focused:
            for k in self.keys:
                key = k.key
                if key == "enter":
                    submitted = True
                    if on_enter:
                        on_enter(value)
                elif key == "backspace":
                    if cur > 0:
                        value = value[:cur - 1] + value[cur:]
                        cur -= 1
                elif key == "delete":
                    value = value[:cur] + value[cur + 1:]
                elif key == "left":
                    cur = max(0, cur - 1)
                elif key == "right":
                    cur = min(len(value), cur + 1)
                elif key == "home":
                    cur = 0
                elif key == "end":
                    cur = len(value)
                elif key == "esc":
                    self.focus = None
                elif key == "v" and "ctrl" in k.mods:
                    from ..core import clipboard
                    clip = clipboard.paste().replace("\n", " ")
                    value = value[:cur] + clip + value[cur:]
                    cur += len(clip)
                elif key == "c" and "ctrl" in k.mods and not password:
                    from ..core import clipboard
                    clipboard.copy(value)
                elif k.char and k.char not in "\n\t":
                    value = value[:cur] + k.char + value[cur:]
                    cur += len(k.char)
            self.keys = []
            self.consumed_keys = True
            self.cursor[fid] = cur
        shown = ("•" * len(value)) if password else value
        px = r.x + self.dp(10)
        avail = r.w - self.dp(20)
        size_px = self.sp(size)
        self.push_clip(r.inflate(-self.dp(6), -2))
        if not shown and not focused:
            self.label(placeholder, px, r.centery, size, t["text3"], anchor="ml", maxw=avail, mono=mono)
        else:
            before = shown[:cur]
            bw = self.text.width(before, size_px, mono=mono)
            shift = max(0, bw - avail + self.dp(4))
            img = self.text.render(shown or " ", size_px, t["text"], mono=mono)
            self.surf.blit(img, (px - shift, r.centery - img.get_height() // 2))
            if not shown and placeholder:
                self.label(placeholder, px, r.centery, size, t["text3"], anchor="ml", maxw=avail, mono=mono)
            if focused and int(self.now * 2) % 2 == 0:
                cx = px - shift + bw
                h = self.text.height(size_px, mono=mono)
                pygame.draw.line(self.surf, t["accent"], (cx, r.centery - h // 2), (cx, r.centery + h // 2), max(1, self.dp(2)))
            if focused:
                self.request_tick(self.now + 0.5)
        self.pop_clip()
        return value, submitted
