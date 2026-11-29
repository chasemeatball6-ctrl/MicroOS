"""MOS Camera: live preview, photos, video, timer, resolution/camera
selection, preview rotation and mirror, thumbnails, automatic reconnect.
Controls sit at the bottom in portrait and on the right in landscape."""
import os
import time

import pygame

from ..camera import capture
from ..core import paths, util
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Choice, Custom
from ..themes.palette import mix


class App(BaseApp):
    fullscreen = True
    keep_alive = False      # never hold the camera in the background
    uses_camera = True
    keep_screen_on = True

    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.cams = []
        self.dev = None
        self.fmts = {}
        self.stream = None
        self.mode = "photo"
        self.recording = None
        self.rec_start = 0
        self.countdown = None
        self.busy = None
        self.last_photo = None
        self.thumb = None
        self.msg = None
        self.preview_rect = None
        self.retry_at = 0
        self.flash = 0
        self.camera_active = False

    # lifecycle ------------------------------------------------------------
    def open(self, intent=None):
        if intent and intent.get("mode") in ("photo", "video"):
            self.mode = intent["mode"]
        self._find_last()

    def resume(self):
        self._find_last()

    def pause(self):
        self._stop()

    def close(self):
        self._stop()

    def _stop(self):
        if self.recording:
            self._stop_recording()
        if self.stream:
            self.stream.stop()
            self.stream = None
        self.camera_active = False

    def _find_last(self):
        try:
            files = sorted((f for f in os.listdir(paths.CAMERA_DIR) if f.lower().endswith((".jpg", ".png", ".mkv", ".avi"))),
                           reverse=True)
        except OSError:
            files = []
        self.last_photo = os.path.join(paths.CAMERA_DIR, files[0]) if files else None
        self.thumb = None

    def _select_device(self):
        self.cams = capture.list_cameras()
        want = self.settings["camera.device"]
        devs = [d for d, _ in self.cams]
        if not devs:
            self.dev = None
            return False
        self.dev = want if want in devs else devs[0]
        self.fmts = capture.formats(self.dev)
        return True

    def cap_size(self):
        w, h = (int(v) for v in self.settings["camera.resolution"].split("x"))
        return capture.best_size(self.fmts, (w, h))

    def _start(self, rect, record_path=None):
        if not self._select_device():
            self.msg = "No camera found - plug in a USB webcam, or connect a ribbon camera with the Pi turned off"
            return
        cw, ch = self.cap_size()
        rot = self.settings["camera.preview_rotation"]
        if rot in (90, 270):
            cw, ch = ch, cw
        s = min(rect.w / float(cw), rect.h / float(ch))
        # preview a little smaller than the screen on large displays to save CPU
        cap = 960.0 if self.shell.metrics.tablet else 640.0
        s = min(s, cap / max(cw, ch)) if max(rect.size) > cap else s
        out = (int(cw * s), int(ch * s))
        if rot in (90, 270):
            out = (out[1], out[0])
        self.stream = capture.Stream(self.dev, self.cap_size(), out, self.fmts, record_path)
        self.msg = None
        self.camera_active = True

    # drawing --------------------------------------------------------------
    def draw(self, ui, rect):
        t = ui.t
        ui.surf.fill((0, 0, 0), rect)
        if not self.settings["camera.allowed"]:
            ui.empty(rect, "camera", "Camera access is off", "Enable it in Settings > Privacy.")
            self._back_button(ui, rect)
            return
        landscape = rect.w > rect.h
        bar = ui.dp(88 if not ui.m.compact else 70)
        if landscape:
            prev = pygame.Rect(rect.x, rect.y, rect.w - bar, rect.h)
            ctrl = pygame.Rect(prev.right, rect.y, bar, rect.h)
        else:
            prev = pygame.Rect(rect.x, rect.y, rect.w, rect.h - bar - ui.dp(30))
            ctrl = pygame.Rect(rect.x, rect.bottom - bar, rect.w, bar)
        if self.preview_rect != prev and self.stream and not self.recording:
            self.stream.stop()
            self.stream = None
        self.preview_rect = prev
        if self.stream is None and self.busy is None and ui.now >= self.retry_at:
            self._start(prev)
            if self.stream is None:
                self.retry_at = ui.now + 2.0
        if self.stream and not self.stream.running and self.stream.error:
            self.msg = self.stream.error
            self.stream.stop()
            self.stream = None
            self.camera_active = False
            if self.recording:
                self.recording = None
                self.toast("Recording stopped: camera disconnected")
            self.retry_at = ui.now + 2.0
        # preview
        if self.stream and self.stream.frame:
            st = self.stream
            img = pygame.image.frombuffer(st.frame, (st.out_w, st.out_h), "RGB")
            rot = self.settings["camera.preview_rotation"]
            if self.settings["camera.mirror"]:
                img = pygame.transform.flip(img, True, False)
            if rot:
                img = pygame.transform.rotate(img, -rot)
            iw, ih = img.get_size()
            fit = min(prev.w / float(iw), prev.h / float(ih))
            if fit > 1.05:   # smaller-than-screen preview: scale up to fill the preview area
                img = pygame.transform.scale(img, (int(iw * fit), int(ih * fit)))
            ui.surf.blit(img, img.get_rect(center=prev.center))
        elif self.msg:
            ui.icon("camera", (prev.centerx, prev.centery - ui.dp(24)), 44, (120, 124, 140), 1.6)
            ui.label(self.msg, prev.centerx, prev.centery + ui.dp(14), 14, (220, 220, 230), True, anchor="c", maxw=prev.w - ui.dp(20))
            ui.label("Waiting for a USB webcam…" if "No camera" in self.msg or "disconnected" in self.msg else "Retrying…",
                     prev.centerx, prev.centery + ui.dp(36), 11, (140, 144, 160), anchor="c")
            ui.request_tick(self.retry_at + 0.05)
        else:
            ui.spinner(prev.center)
        # timer countdown / flash
        if self.countdown:
            left = self.countdown - ui.now
            if left <= 0:
                self.countdown = None
                self._take_photo()
            else:
                ui.label(str(int(left) + 1), prev.centerx, prev.centery, 64, (255, 255, 255), True, anchor="c")
                ui.request_tick(ui.now + 0.1)
        if self.flash > 0:
            ui.rect(prev, (255, 255, 255, int(200 * self.flash)))
            self.flash = max(0.0, self.flash - ui.dt * 4)
            ui.request_anim()
        if self.busy is not None:
            if self.busy.done:
                ok, msg = self.busy.result or (False, self.busy.error)
                self.busy = None
                if ok:
                    self.last_photo = msg
                    self.thumb = None
                    self.toast("Photo saved")
                else:
                    self.toast("Capture failed: %s" % msg)
            else:
                ui.spinner(prev.center, 18)
        if self.recording:
            el = ui.now - self.rec_start
            pygame.draw.circle(ui.surf, (240, 60, 60), (prev.x + ui.dp(20), prev.y + ui.dp(20)), ui.dp(6))
            ui.label(util.human_time(el), prev.x + ui.dp(32), prev.y + ui.dp(20), 13, (255, 255, 255), True, anchor="ml")
            ui.request_tick(ui.now + 0.5)
        # gestures on preview: swipe left/right switches photo/video, tap = nothing.
        # Registered BEFORE the buttons drawn over the preview, so those buttons get their taps.
        ui.region("cam:prev", prev, drag=True)
        self._top_bar(ui, prev)
        self._controls(ui, ctrl, landscape, rect)
        if ui.released and ui.active == "cam:prev" and ui.moved and ui.drag_axis == "x" and not self.recording:
            self.mode = "video" if (ui.px - ui.press_x) < 0 else "photo"

    def _back_button(self, ui, rect):
        if ui.icon_button("cam:back", (rect.x + ui.dp(24), rect.y + ui.dp(24)), "back", 40, (255, 255, 255), (0, 0, 0)):
            self.shell.back()

    def _top_bar(self, ui, prev):
        y = prev.y + ui.dp(24)
        self._back_button(ui, prev)
        x = prev.right - ui.dp(24)
        fg = (255, 255, 255)
        bg = (20, 20, 26)
        if ui.icon_button("cam:settings", (x, y), "gear", 40, fg, bg):
            self._settings_dialog()
        x -= ui.dp(48)
        tm = self.settings["camera.timer"]
        if ui.icon_button("cam:timer", (x, y), "timer", 40, ui.t["accent"] if tm else fg, bg):
            nxt = {0: 3, 3: 10, 10: 0}[tm if tm in (0, 3, 10) else 0]
            self.settings.set("camera.timer", nxt)
            self.toast("Timer %s" % ("off" if not nxt else "%ds" % nxt))
        x -= ui.dp(48)
        if len(self.cams) > 1 and ui.icon_button("cam:switch", (x, y), "flip", 40, fg, bg):
            devs = [d for d, _ in self.cams]
            i = devs.index(self.dev) if self.dev in devs else 0
            self.settings.set("camera.device", devs[(i + 1) % len(devs)])
            self._stop()

    def _controls(self, ui, ctrl, landscape, rect):
        t = ui.t
        pygame.draw.rect(ui.surf, (0, 0, 0), ctrl)
        # mode switch labels
        if landscape:
            c_shutter = ctrl.center
            c_thumb = (ctrl.centerx, ctrl.bottom - ui.dp(40))
            c_mode = (ctrl.centerx, ctrl.y + ui.dp(36))
        else:
            c_shutter = ctrl.center
            c_thumb = (ctrl.x + ui.dp(50), ctrl.centery)
            c_mode = (ctrl.centerx, ctrl.y - ui.dp(14))
        # photo / video toggle
        mw = ui.dp(64)
        for i, m in enumerate(("photo", "video")):
            if landscape:
                r = pygame.Rect(0, 0, mw, ui.dp(24))
                r.center = (c_mode[0], c_mode[1] + (i * 2 - 1) * ui.dp(14))
            else:
                r = pygame.Rect(0, 0, mw, ui.dp(24))
                r.center = (c_mode[0] + (i * 2 - 1) * ui.dp(36), c_mode[1])
            ui.region("cam:mode:" + m, r, focusable=True)
            sel = self.mode == m
            ui.label(m.upper(), r.centerx, r.centery, 11, t["accent"] if sel else (200, 200, 210), sel, anchor="c")
            if ui.clicked("cam:mode:" + m) and not self.recording:
                self.mode = m
        # shutter
        rad = ui.dp(30 if not ui.m.compact else 24)
        sr = pygame.Rect(0, 0, 2 * rad, 2 * rad)
        sr.center = c_shutter
        ui.region("cam:shutter", sr, focusable=True)
        pygame.draw.circle(ui.surf, (255, 255, 255), c_shutter, rad, max(2, ui.dp(3)))
        inner = rad - ui.dp(6) - (ui.dp(3) if ui.is_pressed("cam:shutter") else 0)
        if self.mode == "video":
            if self.recording:
                q = int(inner * 0.8)
                pygame.draw.rect(ui.surf, (240, 60, 60), (c_shutter[0] - q // 2, c_shutter[1] - q // 2, q, q), border_radius=ui.dp(4))
            else:
                pygame.draw.circle(ui.surf, (240, 60, 60), c_shutter, inner)
        else:
            pygame.draw.circle(ui.surf, (255, 255, 255), c_shutter, inner)
        if ui.clicked("cam:shutter") or any(k.key in ("space",) for k in ui.keys):
            self._shutter()
        # thumbnail -> gallery
        tr = pygame.Rect(0, 0, ui.dp(44), ui.dp(44))
        tr.center = c_thumb
        ui.region("cam:thumb", tr, focusable=True)
        pygame.draw.rect(ui.surf, (40, 40, 50), tr, border_radius=ui.dp(10))
        if self.last_photo and self.last_photo.lower().endswith((".jpg", ".png")):
            if self.thumb is None:
                try:
                    img = pygame.image.load(self.last_photo)
                    iw, ih = img.get_size()
                    s = max(tr.w / float(iw), tr.h / float(ih))
                    self.thumb = pygame.transform.smoothscale(img, (int(iw * s) + 1, int(ih * s) + 1))
                except (pygame.error, OSError):
                    self.thumb = False
            if self.thumb:
                ui.push_clip(tr)
                ui.surf.blit(self.thumb, self.thumb.get_rect(center=tr.center))
                ui.pop_clip()
        elif self.last_photo:
            ui.icon("video", tr.center, 20, (220, 220, 230))
        if ui.clicked("cam:thumb") and self.last_photo:
            self.shell.launch("gallery", {"open": self.last_photo})

    def _shutter(self):
        if self.mode == "video":
            if self.recording:
                self._stop_recording()
            else:
                self._start_recording()
            return
        if self.busy is not None or self.countdown:
            return
        tm = self.settings["camera.timer"]
        if tm:
            self.countdown = time.monotonic() + tm
        else:
            self._take_photo()

    def _take_photo(self):
        if not self.dev:
            self.toast("No camera connected")
            return
        os.makedirs(paths.CAMERA_DIR, exist_ok=True)
        path = os.path.join(paths.CAMERA_DIR, time.strftime("IMG_%Y%m%d_%H%M%S.jpg"))
        # free the device for the full-resolution still, then restart preview
        if self.stream:
            self.stream.stop()
            self.stream = None
        self.flash = 1.0
        s = self.settings
        self.busy = util.Task(capture.capture_photo, self.dev, self.cap_size(), self.fmts, path,
                              s["camera.preview_rotation"], s["camera.mirror"])

    def _start_recording(self):
        if not self.dev:
            self.toast("No camera connected")
            return
        os.makedirs(paths.CAMERA_DIR, exist_ok=True)
        ext = ".mkv" if "MJPG" in self.fmts else ".avi"
        path = os.path.join(paths.CAMERA_DIR, time.strftime("VID_%Y%m%d_%H%M%S") + ext)
        if self.stream:
            self.stream.stop()
            self.stream = None
        self._start(self.preview_rect, record_path=path)
        if self.stream:
            self.recording = path
            self.rec_start = time.monotonic()

    def _stop_recording(self):
        path = self.recording
        self.recording = None
        if self.stream:
            self.stream.stop()
            self.stream = None
        if path and os.path.exists(path):
            self.last_photo = path
            self.toast("Video saved")
            self.notify("Video saved", os.path.basename(path))

    def _settings_dialog(self):
        s = self.settings
        sizes = self.fmts.get("MJPG") or self.fmts.get("YUYV") or [(640, 480)]
        opts = [("%dx%d" % sz, "%d × %d" % sz) for sz in sorted(set(sizes))]

        def body(ui, r, dlg):
            from ..settings.form import Form
            f = Form(ui, r, "cam:set")
            if f.row("Resolution", s["camera.resolution"], "camera"):
                self.shell.dialog(Choice("Resolution", opts, s["camera.resolution"],
                                         lambda v: (s.set("camera.resolution", v), self._stop())))
            names = dict(self.cams)
            if f.row("Camera", names.get(self.dev, self.dev or "none"), "flip"):
                self.shell.dialog(Choice("Camera", [(d, n) for d, n in self.cams], self.dev,
                                         lambda v: (s.set("camera.device", v), self._stop())))
            if f.toggle(s, "camera.mirror", "Mirror"):
                pass
            rot = f.segmented("Preview rotation", [(0, "0°"), (90, "90°"), (180, "180°"), (270, "270°")],
                              s["camera.preview_rotation"])
            if rot != s["camera.preview_rotation"]:
                s.set("camera.preview_rotation", rot)
                self._stop()
            f.info("Device", self.dev or "-")
            f.info("Formats", ", ".join(self.fmts) or "-")
            f.finish()
        self.shell.dialog(Custom("Camera settings", body, 380))
