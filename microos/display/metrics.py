"""Adaptive layout metrics (Part 3).

The UI is laid out in density-independent units (dp).  The dp scale grows
sub-linearly with the short side of the screen, so a bigger screen gets
*more room* (more grid columns, two-pane layouts) instead of a stretched
copy of the 3.5" layout.

  320x240  -> scale 0.84, 381x286 dp  "compact"
  480x320  -> scale 1.00, 480x320 dp  "normal"
  320x480  -> scale 1.00, 320x480 dp  "normal" portrait
  800x480  -> scale 1.27, 630x378 dp  "large"
  1024x600 -> scale 1.46, 701x411 dp  "large"
"""


class Metrics:
    def __init__(self, width, height, user_scale=1.0, font_scale=1.0):
        self.w = width
        self.h = height
        short = max(1, min(width, height))
        base = (short / 320.0) ** 0.6
        self.scale = max(0.7, min(2.4, base * float(user_scale or 1.0)))
        self.font_scale = float(font_scale or 1.0)
        self.wdp = width / self.scale
        self.hdp = height / self.scale
        self.portrait = height > width
        self.landscape = not self.portrait
        sdp = min(self.wdp, self.hdp)
        if sdp < 300:
            self.size_class = "compact"
        elif sdp < 360:
            self.size_class = "normal"
        else:
            self.size_class = "large"
        self.compact = self.size_class == "compact"
        # two-pane (list + detail) layouts when wide enough
        self.two_pane = self.wdp >= 560
        # big landscape screens (1280x720 and up, e.g. a 1080p monitor) get a tablet-style shell:
        # taskbar, floating drawer and quick-settings panels, centred content columns
        self.tablet = self.landscape and self.wdp >= 760 and self.hdp >= 420
        self.touch_target = 40 if self.compact else 44

    def dp(self, v):
        return int(round(v * self.scale))

    def sp(self, v):
        """Text size in px."""
        return max(8, int(round(v * self.scale * self.font_scale)))

    def grid(self, cell_w_dp=76, cell_h_dp=84, min_cols=3, max_cols=8, avail_h=None):
        cols = int(self.wdp // cell_w_dp)
        cols = max(min_cols, min(max_cols, cols))
        h = (avail_h / self.scale) if avail_h is not None else self.hdp
        rows = max(1, int(h // cell_h_dp))
        return cols, rows

    def describe(self):
        return "%dx%d %s %s scale %.2f (%dx%d dp)" % (
            self.w, self.h, "portrait" if self.portrait else "landscape",
            self.size_class, self.scale, self.wdp, self.hdp)
