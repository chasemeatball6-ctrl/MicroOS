"""The MicroOS shell: compositor, window/app manager and main loop.

Responsibilities
  * owns the display backend, input manager, toolkit, theme and metrics
  * recomputes layout whenever resolution / rotation / scaling changes
  * draws status bar, navigation bar, home screen, lock screen, shade,
    recents, dialogs, virtual keyboard, toasts and the mouse pointer
  * launches apps lazily, keeps a few in the background, closes the least
    recently used ones under memory pressure, recovers from app crashes
  * global gestures and keys (back / home / recents / shade / power)
  * screen timeout, lock, screensaver, power menu
"""
import importlib
import os
import sys
import time
import traceback

import pygame

from .. import VERSION
from ..core import log, paths, util, priv
from ..core.config import Settings
from ..core.input import InputManager, Ev
from ..database import db
from ..display import backend as backends
from ..display.metrics import Metrics
from ..rotation import transform
from ..interface.ui import UI
from ..interface.text import Text
from ..interface.icons import Icons
from ..interface.keyboard import VirtualKeyboard
from ..themes.palette import Theme, mix
from ..applications import registry
from ..notifications.center import NotificationCenter, HIGH
from ..hardware.sound import Sound
from ..hardware.monitor import HardwareMonitor
from ..power.manager import PowerManager
from . import dialogs, statusbar, navbar, home, lock, shade, recents, powermenu, boot, wizard, wallpaper, screens

L = log.get("shell")


class Shell:
    def __init__(self, backend_kind="auto", size=None, mode="normal", settings=None):
        paths.ensure_dirs()
        self.mode_arg = mode            # normal | safe | firstboot | recovery
        self.settings = settings or Settings()
        if mode in ("safe", "recovery"):
            self.safe_mode = True
        else:
            self.safe_mode = False
        self.backend = backends.create(backend_kind, size, self.settings["display.fb"])
        L.info("MicroOS %s starting on %s backend %s", VERSION, self.backend.name, self.backend.size)
        self.text = Text()
        self.icons = Icons()
        self.ui = UI(self.text, self.icons, self.settings)
        self.input = InputManager(self.settings, self.backend)
        util.set_waker(self.wake)
        self.sound = Sound(self.settings)
        self.notifications = NotificationCenter(self)
        self.power = PowerManager(self)
        self.monitor = HardwareMonitor(self)
        self.osk = VirtualKeyboard(self)
        self.toasts = dialogs.Toasts()
        self.apps_info = {a.id: a for a in registry.discover()}
        self.apps = {}          # running app instances
        self.recent = []        # MRU app ids
        self.thumbs = {}
        self.fg = None          # foreground app id (None = home)
        self.dialogs = []
        self.mode = "boot"
        self.running = True
        self.shade = shade.Shade(self)
        self.home = home.Home(self)
        self.lock = lock.LockScreen(self)
        self.recents = recents.Recents(self)
        self.boot = boot.BootSequence(self)
        self.wizard = None
        self.screensaver = None
        self.frame_hooks = []
        self.pending_screenshot = False
        self.keep_awake = set()
        self.canvas = None
        self._ptr_under = None
        self.last_pointer_t = 0.0
        self.last_physkey_t = 0.0
        self.exit_code = 0
        self.resume = None
        self._last_draw = 0.0
        self._unpresented = False
        self.fast_frames = 0
        self.metrics = None
        self.theme = None
        self.layout_rev = 0
        self.wake_flag = False
        self.next_resize_check = 0
        self.next_flush = 0
        self.fps = 0.0
        self._frame_times = []
        self.settings.on_change(self._setting_changed)
        self.apply_theme()
        self.apply_geometry()
        self.power.apply_brightness()

    # ------------------------------------------------------------------
    # configuration
    def apply_theme(self):
        s = self.settings
        mode = "dark" if self.safe_mode else s["theme.mode"]
        self.theme = Theme(mode, "electric" if self.safe_mode else s["theme.accent"])
        self.text.bold_all = bool(s["theme.bold_text"])
        self.text.cache.clear()
        self.icons.clear()
        wallpaper.clear_cache()
        if self.metrics:
            self.ui.configure(self.canvas, self.metrics, self.theme)

    def apply_geometry(self):
        s = self.settings
        rot = transform.norm(s["display.rotation"])
        phys = self.backend.size
        lw, lh = transform.logical_size(phys, rot)
        self.rotation = rot
        self.canvas = pygame.Surface((lw, lh))
        self.metrics = Metrics(lw, lh, s["display.scale"], s["theme.font_scale"])
        self.input.set_geometry(phys, rot)
        self.ui.configure(self.canvas, self.metrics, self.theme)
        self.text.cache.clear()
        self.icons.clear()
        wallpaper.clear_cache()
        self.layout_rev += 1
        L.info("layout: %s rotation %d", self.metrics.describe(), rot)

    def _setting_changed(self, key, value):
        if key in ("display.rotation", "display.scale", "theme.font_scale") or key == "*":
            self.apply_geometry()
        if key.startswith("theme.") or key == "*":
            self.apply_theme()
        if key == "display.brightness":
            self.power.apply_brightness()
        self.wake()

    def rotate(self, delta=90, force=False):
        """Manual rotation (there is no rotation sensor). Rotation lock blocks the
        quick-settings tile and keyboard shortcut; Settings > Display always works."""
        if self.settings["display.rotation_lock"] and not force:
            self.toast("Rotation is locked - unlock it in quick settings")
            return
        new = (self.settings["display.rotation"] + delta) % 360
        self.settings.set("display.rotation", new)
        self.toast("Rotation %d°" % new)

    def wake(self):
        self.wake_flag = True
        inp = getattr(self, "input", None)
        if inp is not None:
            inp.wake()          # interrupts the input wait at once (evdev: self-pipe; window: SDL event)

    # ------------------------------------------------------------------
    # apps
    def app_info(self, app_id):
        return self.apps_info.get(app_id)

    def visible_apps(self):
        hidden = set(self.settings["apps.hidden"] or [])
        return sorted((a for a in self.apps_info.values() if a.id not in hidden), key=lambda a: a.name.lower())

    def launch(self, app_id, intent=None):
        info = self.apps_info.get(app_id)
        if not info:
            self.toast("App not found: %s" % app_id)
            return None
        if "camera" in info.needs and not self.settings["camera.allowed"]:
            self.dialog(dialogs.Confirm("Camera access is off",
                                        "Allow apps to use the camera? You can change this in Settings > Privacy.",
                                        "Allow", lambda: (self.settings.set("camera.allowed", True), self.launch(app_id, intent))))
            return None
        self._pause_fg()
        app = self.apps.get(app_id)
        try:
            if app is None:
                t0 = time.monotonic()
                app = self._instantiate(info)
                self.apps[app_id] = app
                app.open(intent)
                L.info("launched %s (cold) in %d ms", app_id, (time.monotonic() - t0) * 1000)
            else:
                app.resume()
                if intent is not None:
                    app.open(intent)
        except Exception as e:
            self._crash(app_id, e)
            return None
        self.fg = app_id
        if app_id in self.recent:
            self.recent.remove(app_id)
        self.recent.insert(0, app_id)
        self.home.close_overlays()
        self.shade.close()
        self.recents.open = False
        self._enforce_app_limit()
        self.wake()
        return app

    def _instantiate(self, info):
        if info.system:
            mod = importlib.import_module(info.module)
        else:
            # third-party apps: load from their own folder under a unique module name,
            # so several installed apps can all use "main.py" without clashing
            from importlib import util as iutil
            name = "mosapp_%s" % info.id
            src = os.path.join(info.path, info.module + ".py")
            spec = iutil.spec_from_file_location(name, src, submodule_search_locations=[info.path])
            mod = iutil.module_from_spec(spec)
            sys.modules[name] = mod
            spec.loader.exec_module(mod)
        cls = getattr(mod, "App", None) or getattr(mod, "MainApp")
        return cls(self, info)

    def reload_apps(self):
        """Re-scan installed apps (after the App Store installs or removes one)."""
        self.apps_info = {a.id: a for a in registry.discover()}
        self.home._validate()

    def _pause_fg(self):
        if self.fg and self.fg in self.apps:
            self.capture_thumb(self.fg)
            try:
                self.apps[self.fg].pause()
            except Exception:
                L.exception("pause failed")
        self.ui.focus = None

    def capture_thumb(self, app_id):
        try:
            r = self.content_rect()
            sub = self.canvas.subsurface(r.clip(self.canvas.get_rect()))
            w = self.ui.dp(150)
            h = max(1, int(sub.get_height() * w / float(max(1, sub.get_width()))))
            self.thumbs[app_id] = pygame.transform.smoothscale(sub, (w, h))
        except (ValueError, pygame.error):
            pass

    def go_home(self):
        if self.mode_arg == "recovery":
            if self.fg != "recovery":
                self.launch("recovery", {"boot": True})
            return
        self._pause_fg()
        self.fg = None
        self.recents.open = False
        self.shade.close()
        self.home.close_overlays()
        self.home.page_to(0)

    def close_app(self, app_id):
        app = self.apps.pop(app_id, None)
        if app:
            try:
                app.close()
            except Exception:
                L.exception("close failed")
        self.thumbs.pop(app_id, None)
        if app_id in self.recent:
            self.recent.remove(app_id)
        if self.fg == app_id:
            self.fg = None
        # drop module references for third party apps; system modules stay importable
        self.wake()

    def close_all_apps(self):
        for a in list(self.apps):
            self.close_app(a)

    def _enforce_app_limit(self):
        limit = 1 if self.monitor.low_memory else 4
        bg = [a for a in self.recent if a in self.apps and a != self.fg]
        for a in bg[limit:]:
            L.info("closing background app %s (limit %d)", a, limit)
            self.close_app(a)
        # apps that don't want to live in background
        for a in list(self.apps):
            if a != self.fg and not self.apps[a].keep_alive:
                self.close_app(a)

    def reclaim_memory(self):
        for a in [x for x in self.recent if x != self.fg]:
            self.close_app(a)
        self.text.cache.clear()
        self.icons.clear()
        self.thumbs.clear()
        wallpaper.clear_cache()
        import gc
        gc.collect()

    def _crash(self, app_id, exc):
        tb = traceback.format_exc()
        L.error("app %s crashed:\n%s", app_id, tb)
        try:
            db.x("INSERT INTO crashes(app,error,ts) VALUES(?,?,?)", (app_id, tb[-2000:], time.time()))
        except Exception:
            pass
        name = self.apps_info[app_id].name if app_id in self.apps_info else app_id
        self.close_app(app_id)
        self.fg = None
        self.dialog(dialogs.Confirm("%s stopped" % name, "%s: %s" % (exc.__class__.__name__, str(exc)[:160]),
                                    "Restart app", lambda: self.launch(app_id), cancel="Close"))

    def current_app(self):
        return self.apps.get(self.fg) if self.fg else None

    def keep_screen_on(self):
        app = self.current_app()
        return bool(self.keep_awake) or bool(app and getattr(app, "keep_screen_on", False))

    # ------------------------------------------------------------------
    # dialogs, toasts
    def dialog(self, d):
        self.dialogs.append(d)
        self.wake()
        return d

    def toast(self, msg, secs=2.5):
        self.toasts.add(msg, secs)
        self.wake()

    def confirm(self, title, message, ok, on_ok, danger=False):
        return self.dialog(dialogs.Confirm(title, message, ok, on_ok, danger=danger))

    def prompt(self, title, value, on_ok, **kw):
        return self.dialog(dialogs.Prompt(title, value, on_ok, **kw))

    def menu(self, pos, items, title=None):
        return self.dialog(dialogs.Menu(pos, items, title))

    # ------------------------------------------------------------------
    # navigation
    def back(self):
        if self.dialogs:
            self.dialogs.pop()
        elif self.shade.is_open():
            self.shade.close()
        elif self.recents.open:
            self.recents.open = False
        elif self.ui.focus:
            self.ui.focus = None
        elif self.mode != "main":
            if self.mode == "wizard" and self.wizard:
                self.wizard.back()
        elif self.fg:
            app = self.apps.get(self.fg)
            handled = False
            try:
                handled = app.back() if app else False
            except Exception as e:
                self._crash(self.fg, e)
                return
            if not handled:
                self.go_home()
        else:
            self.home.back()
        self.wake()

    def toggle_recents(self):
        if self.mode != "main":
            return
        if self.fg:
            self.capture_thumb(self.fg)
        self.recents.open = not self.recents.open
        self.shade.close()

    def screenshot(self, notify=True):
        os.makedirs(paths.SCREENSHOTS, exist_ok=True)
        name = time.strftime("Screenshot_%Y%m%d_%H%M%S.png")
        path = os.path.join(paths.SCREENSHOTS, name)
        try:
            pygame.image.save(self.canvas, path)
        except pygame.error as e:
            self.toast("Screenshot failed: %s" % e)
            return None
        if notify:
            self.notifications.post("screenshot", "Screenshot saved", name, 1,
                                    action=lambda: self.launch("gallery", {"open": path}))
        return path

    # ------------------------------------------------------------------
    # layout
    def osk_visible(self):
        if not self.ui.focus:
            return False
        mode = self.settings["keyboard.osk"]
        if mode == "never":
            return False
        if mode == "always":
            return True
        kinds = self.input.kinds_present()
        if "keyboard" not in kinds:
            return True
        # A keyboard-like device is present (it may just be a wireless mouse receiver): show the
        # on-screen keyboard unless the user has really been typing on a physical keyboard since
        # their last tap or click.
        return self.last_pointer_t >= self.last_physkey_t

    def osk_rect(self):
        """Where the on-screen keyboard is drawn (None when hidden): at the bottom, above the
        navigation bar. Apps, the wizard and dialogs lay themselves out above this."""
        if not self.osk_visible():
            return None
        W, H = self.canvas.get_size()
        nav = self.bars()[1] if self.mode == "main" else 0
        kh = self.osk.height(self.ui)
        return pygame.Rect(0, H - nav - kh, W, kh)

    def bars(self):
        app = self.current_app()
        full = self.mode == "main" and app is not None and app.fullscreen and not self.recents.open
        m = self.metrics
        sb = 0 if full else self.ui.dp(20 if m.compact else 24)
        if full or self.mode in ("boot", "screensaver"):
            nav = 0
        elif self.mode in ("lock", "wizard"):
            nav = 0
        elif m.compact and m.landscape and self.osk_visible():
            nav = 0   # tiny landscape screens: the keyboard needs the room (it has its own hide key)
        elif m.tablet:
            nav = self.ui.dp(52)          # tablet taskbar (shown on home and in apps)
        elif self.settings["nav.mode"] == "gestures":
            nav = self.ui.dp(16)
        else:
            nav = self.ui.dp(36 if m.compact else 42)
        return sb, nav

    def content_rect(self):
        W, H = self.canvas.get_size()
        sb, nav = self.bars()
        osk = self.osk.height(self.ui) if self.osk_visible() else 0
        return pygame.Rect(0, sb, W, max(10, H - sb - nav - osk))

    def screen_rect(self):
        return self.canvas.get_rect()

    # ------------------------------------------------------------------
    # frame
    def frame(self, ev, present=True):
        ui = self.ui
        if ev is not None:
            if ev.type in ("down", "rclick"):
                self.last_pointer_t = time.monotonic()
            elif ev.type == "key" and ev.src != "osk":
                self.last_physkey_t = time.monotonic()
        ui.begin(ev)
        t0 = time.monotonic()
        try:
            self.draw()
        except Exception as e:
            # a crash in the foreground app must not take the shell down
            if self.fg:
                self.ui.clip_stack = []
                self.ui.scroll_stack = []
                self.canvas.set_clip(None)
                self._crash(self.fg, e)
            else:
                raise
        # global keys not consumed by widgets
        for k in list(ui.keys):
            self.global_key(k)
        ui.end()
        self.canvas.set_clip(None)
        self.overlay_effects()
        self._unpresented = not present
        if present:
            self.backend.present(self.canvas, self.rotation)
            if self.pending_screenshot and self.ui.state.get("shade:amt", 0) < 0.01:
                self.pending_screenshot = False
                self.screenshot()
            for hook in list(self.frame_hooks):
                try:
                    hook(self.canvas)
                except Exception:
                    L.exception("frame hook failed")
                    self.frame_hooks.remove(hook)
        dt = time.monotonic() - t0
        self._frame_times.append(dt)
        if len(self._frame_times) > 30:
            self._frame_times.pop(0)

    def draw(self):
        ui = self.ui
        t = self.theme
        W, H = self.canvas.get_size()
        screen = self.canvas.get_rect()
        if self.mode == "boot":
            self.boot.draw(ui, screen)
            if self.boot.finished():
                self._after_boot()
            return
        if self.mode == "screensaver":
            self.screensaver.draw(ui, screen)
            return
        if self.mode == "wizard":
            self.wizard.draw(ui, screen)
            self.draw_overlays(screen)
            return
        if self.mode == "lock":
            self.lock.draw(ui, screen)
            statusbar.draw(self, ui, pygame.Rect(0, 0, W, self.bars()[0]), transparent=True)
            self.draw_overlays(screen)
            return
        # main
        sb, nav = self.bars()
        content = self.content_rect()
        app = self.current_app()
        if app is None:
            wallpaper.draw(self, ui, screen)
            self.home.draw(ui, pygame.Rect(0, sb, W, H - sb - nav))
        else:
            self.canvas.fill(t["bg"])
            r = content if not app.fullscreen else pygame.Rect(0, 0, W, H - (self.osk.height(ui) if self.osk_visible() else 0))
            app.draw(ui, r)
            ui.clip_stack = []
            ui.scroll_stack = []
            self.canvas.set_clip(None)
        if sb:
            statusbar.draw(self, ui, pygame.Rect(0, 0, W, sb), transparent=app is None)
        if nav:
            navbar.draw(self, ui, pygame.Rect(0, H - nav, W, nav), transparent=app is None)
        navbar.edge_gestures(self, ui, screen, sb, nav)
        if self.recents.open:
            self.recents.draw(ui, pygame.Rect(0, sb, W, H - sb - nav))
        self.draw_overlays(screen)

    def draw_overlays(self, screen):
        ui = self.ui
        self.shade.draw(ui, screen)
        statusbar.banner(self, ui, screen)
        kb = self.osk_rect()
        # dialogs get the area above the keyboard, so their fields and buttons stay visible
        area = pygame.Rect(screen.x, screen.y, screen.w, (kb.y if kb else screen.bottom) - screen.y)
        for d in list(self.dialogs):
            if d is self.dialogs[-1]:
                d.draw(ui, area)
            if d.closed and d in self.dialogs:
                self.dialogs.remove(d)
        # The on-screen keyboard is drawn LAST (above dialogs and their dimmed backdrop) so its
        # keys get the taps. Drawn here for every mode - apps, lock screen and setup wizard.
        kb = self.osk_rect()
        if kb:
            self.osk.draw(ui, kb)
        self.toasts.draw(ui, screen)

    def overlay_effects(self):
        ui = self.ui
        a = self.power.soft_dim_alpha()
        if a > 0:
            # cached black layer with surface alpha (no per-frame full-screen allocation;
            # SDL's surface-alpha blit is the fastest way to darken the whole frame)
            ov = getattr(self, "_dim_layer", None)
            if ov is None or ov.get_size() != self.canvas.get_size():
                ov = self._dim_layer = pygame.Surface(self.canvas.get_size())
                ov.fill((0, 0, 0))
            ov.set_alpha(a)
            self.canvas.blit(ov, (0, 0))
        if self.settings["display.magnifier"] and self.mode == "main":
            self._magnifier()
        if self.settings["dev.show_touches"] and ui.down:
            pygame.draw.circle(self.canvas, self.theme["accent"], (ui.px, ui.py), ui.dp(14), 2)
        if self.settings["dev.show_fps"] and self._frame_times:
            avg = sum(self._frame_times) / len(self._frame_times)
            ui.label("%.1f ms/frame" % (avg * 1000), 4, self.canvas.get_height() - 4, 10, (0, 255, 120), anchor="bl")
        self._ptr_under = None
        if self.backend.soft_cursor:
            self._draw_pointer()

    # ------------------------------------------------------------------
    # mouse-pointer fast path: when the mouse only moves and nothing under it changes,
    # repaint just the pointer instead of re-rendering the whole screen (big win at 1080p)
    def _pointer_rect(self):
        p = self.input.pointer
        s = self.metrics.scale * float(self.settings["mouse.pointer_size"] or 1.0)
        x, y = p.pos
        return pygame.Rect(x - 2, y - 2, int(15 * s) + 6, int(22 * s) + 6).clip(self.canvas.get_rect())

    def _draw_pointer(self):
        p = self.input.pointer
        if not p.visible:
            self._ptr_under = None
            return None
        r = self._pointer_rect()
        if r.w and r.h:
            self._ptr_under = (r, self.canvas.subsurface(r).copy())
        p.draw(self.canvas, self.metrics.scale, self.theme["accent"])
        return r

    def _pointer_fast_ok(self, e):
        ui = self.ui
        if e.type != "hover" or e.src != "mouse" or self._ptr_under is None or self._unpresented:
            return False
        if not (self.backend.supports_rects and self.backend.soft_cursor) or self.rotation % 360:
            return False
        if ui.down or ui.anim_req or (ui.tick_at and time.monotonic() >= ui.tick_at - 0.01):
            return False
        if self.mode in ("boot", "screensaver") or self.settings["display.magnifier"] or self.settings["dev.show_fps"]:
            return False
        app = self.current_app()
        if app is not None and getattr(app, "wants_hover", False):
            return False
        return ui.hit(e.x, e.y) == ui.hot

    def _pointer_fast(self, e):
        ui = self.ui
        old_r, under = self._ptr_under
        self.canvas.blit(under, old_r.topleft)
        ui.px, ui.py, ui.src = e.x, e.y, "mouse"
        new_r = self._draw_pointer()
        self.backend.present_rects(self.canvas, [old_r] + ([new_r] if new_r else []))
        self.fast_frames += 1

    def _magnifier(self):
        ui = self.ui
        W, H = self.canvas.get_size()
        src_w = W // 4
        src_h = H // 6
        x = min(max(0, ui.px - src_w // 2), W - src_w)
        y = min(max(0, ui.py - src_h // 2), H - src_h)
        try:
            sub = self.canvas.subsurface((x, y, src_w, src_h)).copy()
        except ValueError:
            return
        big = pygame.transform.scale(sub, (src_w * 2, src_h * 2))
        bx = W - big.get_width() - ui.dp(8) if ui.px < W // 2 else ui.dp(8)
        by = self.bars()[0] + ui.dp(8)
        self.canvas.blit(big, (bx, by))
        pygame.draw.rect(self.canvas, self.theme["accent"], (bx, by, big.get_width(), big.get_height()), 2)

    def global_key(self, k):
        key = k.key
        if self.mode == "boot":
            return
        if key in ("esc", "back") or (key == "backspace" and not self.ui.focus):
            self.back()
        elif key in ("super", "homepage"):
            if self.mode == "main":
                self.go_home()
        elif key == "recents":
            self.toggle_recents()
        elif key == "menu":
            if self.mode == "main":
                self.shade.toggle()
        elif key == "print":
            self.screenshot()
        elif key == "volumeup" or key == "volumedown" or key == "mute":
            v = self.settings["sound.volume"]
            v = 0 if key == "mute" else v + (10 if key == "volumeup" else -10)
            v = self.sound.set_volume(v)
            self.shade.show_hud("volume", v)
        elif key in ("brightnessup", "brightnessdown"):
            b = self.settings["display.brightness"] + (10 if key == "brightnessup" else -10)
            self.power.set_brightness(b)
            self.shade.show_hud("brightness", self.settings["display.brightness"])
        elif key in ("playpause", "play", "pause", "nextsong", "previoussong", "stopcd"):
            music = self.apps.get("music")       # media keys control Music from anywhere
            if music:
                music.media_key(key)
            elif key in ("playpause", "play"):
                self.launch("music")
        elif key == "r" and {"ctrl", "alt"} <= k.mods:
            self.rotate(90)
        elif key == "f5" and self.settings["dev.enabled"]:
            self.apply_geometry()

    # ------------------------------------------------------------------
    # state transitions
    def _after_boot(self):
        try:
            up = float(open("/proc/uptime").read().split()[0])
        except (OSError, ValueError):
            up = 0.0
        L.info("interface ready: %.1f s after MicroOS started, %.1f s after power-on", time.monotonic() - self.started, up)
        # Python's garbage collector can pause for tens of ms on the Pi in the middle of an
        # animation: move everything created during start-up out of its way, and collect less often
        import gc
        gc.collect()
        gc.freeze()
        gc.set_threshold(20000, 50, 100)
        if self.mode_arg == "recovery":
            self.mode = "main"
            self.launch("recovery", {"boot": True})
            screens.save_boot_splash(self)
            return
        if self.settings["net.file_sharing"] and not self.safe_mode:
            from ..applications import filesharing_server
            filesharing_server.start(self)
        resume = self.resume
        self.resume = None
        if self.mode_arg == "firstboot" or not self.settings["setup.done"]:
            self.start_wizard()
        elif resume and resume.get("unlocked"):
            # back from the web browser: straight to where the user was (no boot animation, no PIN)
            self.mode = "main"
            app = resume.get("app")
            if app in self.apps_info:
                self.launch(app)
        else:
            self.mode = "lock"
            self.lock.reset()
            for a in self.settings["startup.apps"] or []:
                if a in self.apps_info and not self.safe_mode:
                    try:
                        app = self._instantiate(self.apps_info[a])
                        self.apps[a] = app
                        app.open(None)
                        self.recent.append(a)
                    except Exception:
                        L.exception("startup app %s failed", a)
        if self.safe_mode:
            self.notifications.post("recovery", "Safe mode", "Custom settings and startup apps are disabled. "
                                    "Restart normally from the power menu.", HIGH, key="safemode", persistent=True)
        if self.settings["sound.startup"]:
            self.sound.startup()
        from ..settings import resolution
        resolution.check_pending(self)
        screens.save_boot_splash(self)

    # ------------------------------------------------------------------
    # Web focus mode: MicroOS exits so the full browser gets the whole Pi; mos-session
    # runs the browser and then starts MicroOS again, which resumes where it was.
    RESUME_MAX_AGE = 24 * 3600

    def _resume_path(self):
        return os.path.join(paths.RUN_DIR, "resume.json")

    def request_web(self, url):
        import json
        try:
            os.makedirs(paths.RUN_DIR, exist_ok=True)
            with open(os.path.join(paths.RUN_DIR, "web-request"), "w") as f:
                f.write(url)
            with open(self._resume_path(), "w") as f:
                json.dump({"t": time.time(), "unlocked": self.mode == "main", "app": "web"}, f)
        except OSError as e:
            L.error("cannot start the web browser: %s", e)
            self.toast("Could not start the browser")
            return
        L.info("web focus mode: closing everything for %s", url)
        self.exit_code = 10
        self.running = False

    def take_resume(self):
        """The saved state from before the browser ran (once), or None."""
        import json
        p = self._resume_path()
        try:
            with open(p) as f:
                d = json.load(f)
            os.remove(p)
        except (OSError, ValueError):
            return None
        if time.time() - float(d.get("t", 0)) > self.RESUME_MAX_AGE:
            return None
        return d

    def start_wizard(self):
        self.wizard = wizard.Wizard(self)
        self.mode = "wizard"

    def finish_wizard(self):
        self.settings.set("setup.done", True)
        self.wizard = None
        self.mode = "main"
        self.fg = None
        self.toast("Welcome to MicroOS")

    def unlock(self):
        self.mode = "main"
        self.wake()

    def lock_now(self):
        if self.settings["setup.done"] and self.mode == "main":
            self.mode = "lock"
            self.lock.reset()
            self.shade.close()

    def on_screen_off(self):
        self.lock_now()
        if self.mode == "screensaver":
            self.mode = "lock"
        # release camera etc.
        app = self.current_app()
        if app and getattr(app, "uses_camera", False):
            self._pause_fg()
            self.fg = None

    def start_screensaver(self):
        from .screensaver import Screensaver
        self.screensaver = Screensaver(self, self.mode)
        self.lock_now()
        self.mode = "screensaver"
        self.wake()

    def stop_screensaver(self):
        self.mode = "lock" if self.settings["setup.done"] else "main"
        self.screensaver = None
        self.power.activity()

    def open_power_menu(self):
        self.dialog(powermenu.PowerMenu(self))

    def show_system_screen(self, kind):
        screens.draw_system_screen(self, kind)
        self.backend.present(self.canvas, self.rotation)

    def save_session(self):
        try:
            self.settings.save()
        except OSError:
            pass

    # ------------------------------------------------------------------
    # event pre-processing
    def handle_power_event(self, ev):
        if ev.key == "long":
            self.power.shutdown("poweroff")
            return
        if not self.power.screen_on:
            self.power.screen_on_()
            return
        act = self.settings["power.button_short"]
        if act == "screen":
            self.power.screen_off()
        elif act == "sleep":
            self.power.screen_off()
        else:
            if self.dialogs and isinstance(self.dialogs[-1], powermenu.PowerMenu):
                self.dialogs.pop()
            else:
                self.open_power_menu()

    def preprocess(self, ev):
        """Return True if the event was consumed before reaching the UI."""
        if ev.type == "quit":
            self.running = False
            return True
        if ev.type == "power":
            self.handle_power_event(ev)
            return True
        if ev.type == "devices":
            self.wake()
            return False
        if ev.type in ("down", "move", "up", "key", "wheel", "rclick", "hover", "pinch"):
            if not self.power.screen_on:
                if ev.type in ("down", "key", "rclick"):
                    self.power.screen_on_()
                return True
            if self.mode == "screensaver" and ev.type in ("down", "key", "rclick"):
                self.stop_screensaver()
                return True
            dim = self.power.dimmed
            self.power.activity()
            if dim and ev.type == "down":
                return False
        return False

    # ------------------------------------------------------------------
    def periodic(self, now):
        if now >= self.next_resize_check:
            self.next_resize_check = now + 5.0
            new = self.backend.poll_resize()
            if new:
                self.apply_geometry()
                self.input.set_geometry(new, self.rotation)
        if self.power.screen_on and self.mode != "boot":
            self.monitor.check(now)
            self.power.tick()
            if self.mode == "main":
                self._enforce_app_limit()
        if now >= self.next_flush:
            self.next_flush = now + 2.0
            self.settings.flush_if_dirty()
        if now >= getattr(self, "next_clock", 0) and self.mode != "boot":
            self.next_clock = now + 1.0
            from ..applications import clock as clockmod
            clockmod.tick(self)
            from ..recovery import backup as bk
            if bk.auto_backup_due(self.settings) and not getattr(self, "_auto_bk", None):
                self._auto_bk = util.Task(self._auto_backup)
            self._auto_update_check()
        self.boot_ok_mark(now)

    def _auto_update_check(self):
        """Settings > Updates > Check automatically: once a day (6 h after a failure), only when
        an update server is configured. Shows a notification when a newer version exists."""
        s = self.settings
        task = getattr(self, "_upd_task", None)
        if task is not None:
            if not task.done:
                return
            self._upd_task = None
            if task.error:
                s.set("update.last_check", time.time() - 18 * 3600, defer=True)   # retry in ~6 h
            elif task.result:
                v = task.result.get("version", "?")
                self.notifications.post("updates", "MicroOS %s is available" % v, "Tap to open Updates", 1,
                                        key="update:available", action=lambda: self.launch("updates"))
            return
        if not (s["update.auto_check"] and s["update.server"]) or self.safe_mode:
            return
        if time.time() - float(s.get("update.last_check", 0) or 0) < 24 * 3600:
            return
        s.set("update.last_check", time.time(), defer=True)
        from ..applications import updates as upd
        self._upd_task = util.Task(upd.check, s["update.server"])

    _boot_marked = False

    def _auto_backup(self):
        from ..recovery import backup as bk
        try:
            bk.create(False)
            self.settings.set("backup.last", time.time(), defer=True)
            bk.prune(self.settings["backup.keep"])
        finally:
            self._auto_bk = None

    def boot_ok_mark(self, now):
        """Tell the session supervisor that the UI started successfully (resets the crash counter)."""
        if not self._boot_marked and self.mode != "boot" and now - self.started > 30:
            self._boot_marked = True
            try:
                os.makedirs(paths.RUN_DIR, exist_ok=True)
                with open(os.path.join(paths.RUN_DIR, "ui-ok"), "w") as f:
                    f.write(str(time.time()))
                with open(os.path.join(paths.STATE_DIR, "ui-failures"), "w") as f:
                    f.write("0")
            except OSError:
                pass
            if os.path.exists(os.path.join(paths.STATE_DIR, "update-pending.json")):
                util.bg(priv.call, "update-confirm")

    def compute_timeout(self, now):
        ui = self.ui
        if ui.anim_req and self.power.screen_on:
            # frame pacing: wait only until the next frame slot (60 fps, 30 in power saver),
            # not a whole frame interval after every frame (which halved the frame rate on the Pi)
            period = (1 / 30.0) if self.settings["power.saver"] else (1 / 60.0)
            return max(0.0, self._last_draw + period - now)
        deadlines = [now + self.idle_interval()]
        if ui.tick_at:
            deadlines.append(ui.tick_at)
        # minute boundary for the clock
        deadlines.append(now + (60 - time.localtime().tm_sec) + 0.05)
        d = self.power.deadline()
        if d:
            deadlines.append(d)
        if self.notifications.banner:
            deadlines.append(self.notifications.banner_until)
        return max(0.0, min(deadlines) - now)

    def idle_interval(self):
        """Redraw heartbeat when nothing asked for a frame: every second while background jobs
        show progress, otherwise every 10 s (the clock has its own minute deadline)."""
        return 1.0 if util.running_tasks() else 10.0

    def run(self, script=None):
        """Main loop. script: optional iterable of Ev for automated tests. Returns the exit code
        (10 = open the web browser, see request_web)."""
        self.started = time.monotonic()
        if self.mode_arg != "recovery":
            self.resume = self.take_resume()
        if self.resume:
            self.boot.MIN_TIME = 0.2       # coming back from the browser: no boot animation
        self.boot.start()
        last_draw = 0.0
        while self.running:
            now = time.monotonic()
            self.periodic(now)
            timeout = self.compute_timeout(now)
            if script is not None:
                evs = script.next_events(self)
                if evs is None:
                    break
                if self.input.queue:      # keys posted by the on-screen keyboard, as input.poll() would return
                    evs = list(self.input.queue) + list(evs)
                    self.input.queue.clear()
            else:
                evs = self.input.poll(timeout)
            evs = coalesce(evs)
            consumed = [e for e in evs if self.preprocess(e)]
            evs = [e for e in evs if e not in consumed]
            if not self.running:
                break
            if not self.power.screen_on:
                continue
            now = time.monotonic()
            due = self.ui.anim_req or self.wake_flag or (self.ui.tick_at and now >= self.ui.tick_at - 0.01) \
                or now - last_draw >= self.idle_interval() or consumed
            if not evs and not due:
                continue
            self.wake_flag = False
            if not evs:
                self.frame(None)
            for i, e in enumerate(evs):
                if self._pointer_fast_ok(e):
                    self._pointer_fast(e)
                    continue
                self.frame(e, present=(i == len(evs) - 1))
            last_draw = self._last_draw = time.monotonic()
        self.shutdown_cleanup()
        return self.exit_code

    def shutdown_cleanup(self):
        self.close_all_apps()
        self.settings.flush_if_dirty(0)
        db.close()
        self.backend.close()


def coalesce(evs):
    """Merge consecutive pointer moves so slow frames don't build a backlog."""
    out = []
    for e in evs:
        if out and e.type in ("move", "hover") and out[-1].type == e.type and out[-1].src == e.src:
            out[-1] = e
        else:
            out.append(e)
    return out
