"""Touchscreen calibration (Part 3 / Part 8).

Shows five targets; raw touch positions (after the orientation fixes but
before the current calibration) are collected and a least-squares affine
transform is solved.  Works after rotation because targets are converted
to the panel's physical space.  Esc / the Cancel button aborts; the old
calibration stays active until the new one is accepted.
"""
import pygame

from ..launcher.dialogs import Dialog
from ..rotation import transform

POINTS = [(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9), (0.5, 0.5)]


class CalibrationScreen(Dialog):
    def __init__(self, shell):
        self.shell = shell
        self.i = 0
        self.raw = []
        self.targets = []
        self.result = None
        self.pending = None
        shell.input.raw_touch_hook = self._raw

    def _raw(self, kind, nx, ny):
        if kind in ("down", "move"):
            self.pending = (nx, ny)
        elif kind == "up" and self.pending:
            if self._hits_cancel(self.pending):
                self.close()
            else:
                self._record(self.pending)
            self.pending = None
        self.shell.wake()

    def _hits_cancel(self, raw):
        """Map a raw point through the *current* calibration to see if Cancel was tapped."""
        sh = self.shell
        cr = getattr(self, "cancel_rect", None)
        if cr is None:
            return False
        nx, ny = transform.compose_touch(raw[0], raw[1], matrix=sh.settings["touch.calibration"])
        pw, ph = sh.input.phys
        lx, ly = transform.phys_to_logical(nx * (pw - 1), ny * (ph - 1), sh.input.phys, sh.rotation)
        return cr.inflate(sh.ui.dp(20), sh.ui.dp(20)).collidepoint(lx, ly)

    def _target_phys_norm(self, lx, ly):
        sh = self.shell
        px, py = transform.logical_to_phys(lx, ly, sh.input.phys, sh.rotation)
        pw, ph = sh.input.phys
        return px / float(pw - 1), py / float(ph - 1)

    def _record(self, raw):
        W, H = self.shell.canvas.get_size()
        fx, fy = POINTS[self.i]
        self.raw.append(raw)
        self.targets.append(self._target_phys_norm(fx * W, fy * H))
        self.i += 1
        if self.i >= len(POINTS):
            try:
                self.result = transform.solve_affine(self.raw, self.targets)
            except ValueError:
                self.result = "error"
            self.shell.input.raw_touch_hook = None   # normal touch again for Save / Retry

    def close(self):
        self.shell.input.raw_touch_hook = None
        super().close()

    def draw(self, ui, screen):
        t = ui.t
        sh = self.shell
        ui.blocker("cal:bg", screen)
        ui.surf.fill((0, 0, 0))
        if any(k.key == "esc" for k in ui.keys):
            self.close()
            return
        if self.result is not None:
            ok = self.result != "error"
            ui.label("Calibration complete" if ok else "Calibration failed", screen.centerx, screen.centery - ui.dp(40), 18,
                     (255, 255, 255), True, anchor="c")
            ui.label("Tap Save to keep it." if ok else "Points were too close together. Try again.", screen.centerx,
                     screen.centery - ui.dp(14), 12, (180, 184, 200), anchor="c")
            if ui.button("cal:retry", (screen.centerx - ui.dp(130), screen.centery + ui.dp(10), ui.dp(120), ui.dp(40)), "Retry", "tonal"):
                self.__init__(sh)
            if ok and ui.button("cal:save", (screen.centerx + ui.dp(10), screen.centery + ui.dp(10), ui.dp(120), ui.dp(40)), "Save"):
                sh.settings.set("touch.calibration", [round(v, 6) for v in self.result])
                sh.toast("Touch calibration saved")
                self.close()
            return
        W, H = screen.size
        fx, fy = POINTS[self.i]
        c = (int(fx * W), int(fy * H))
        r = ui.dp(16)
        pygame.draw.circle(ui.surf, t["accent"], c, r, max(2, ui.dp(2)))
        pygame.draw.line(ui.surf, (255, 255, 255), (c[0] - r - 6, c[1]), (c[0] + r + 6, c[1]), 1)
        pygame.draw.line(ui.surf, (255, 255, 255), (c[0], c[1] - r - 6), (c[0], c[1] + r + 6), 1)
        ui.label("Touch the centre of the target (%d of %d)" % (self.i + 1, len(POINTS)), W // 2, int(H * 0.32), 13,
                 (230, 230, 240), anchor="c")
        ui.label("Press Esc or tap Cancel to stop", W // 2, int(H * 0.32) + ui.dp(22), 11, (130, 134, 150), anchor="c")
        self.cancel_rect = pygame.Rect(W // 2 - ui.dp(50), int(H * 0.62), ui.dp(100), ui.dp(36))
        if ui.button("cal:cancel", self.cancel_rect, "Cancel", "tonal"):
            self.close()
            return
        # Without a touchscreen (simulator / mouse) the pointer position stands in for raw touch
        if ui.tapped and ui.src == "mouse" and ui.hot == "cal:bg":
            nx, ny = self._target_phys_norm(ui.px, ui.py)
            self._record((nx, ny))
