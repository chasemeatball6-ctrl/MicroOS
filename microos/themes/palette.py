"""MicroOS design language colours (Part 2 / Part 5 / Part 18).

Brand: black, dark charcoal, electric blue, purple.
"""

ACCENTS = {
    "electric": ("Electric blue", (47, 123, 255)),
    "purple": ("Purple", (139, 92, 246)),
    "cyan": ("Cyan", (34, 200, 238)),
    "green": ("Green", (34, 197, 94)),
    "amber": ("Amber", (245, 158, 11)),
    "pink": ("Pink", (236, 72, 153)),
    "red": ("Red", (239, 68, 68)),
    "teal": ("Teal", (20, 184, 166)),
}

BRAND_BLUE = (47, 123, 255)
BRAND_PURPLE = (139, 92, 246)
BRAND_BLACK = (6, 6, 10)
BRAND_CHARCOAL = (22, 22, 30)

MODES = {
    "dark": {
        "bg": (8, 8, 12), "surface": (22, 22, 30), "surface2": (32, 32, 44), "surface3": (46, 46, 62),
        "text": (242, 243, 247), "text2": (160, 165, 185), "text3": (105, 110, 130),
        "divider": (44, 44, 58), "scrim": (0, 0, 0, 150), "danger": (248, 82, 82),
        "ok": (52, 211, 120), "warn": (250, 180, 40), "on_accent": (255, 255, 255),
        "bar": (0, 0, 0, 110), "shade": (14, 14, 20, 238),
    },
    "light": {
        "bg": (244, 245, 249), "surface": (255, 255, 255), "surface2": (234, 236, 243), "surface3": (218, 221, 232),
        "text": (18, 18, 26), "text2": (88, 92, 110), "text3": (140, 144, 160),
        "divider": (220, 222, 232), "scrim": (0, 0, 0, 110), "danger": (214, 48, 48),
        "ok": (22, 160, 80), "warn": (200, 130, 0), "on_accent": (255, 255, 255),
        "bar": (255, 255, 255, 120), "shade": (246, 247, 251, 240),
    },
    "contrast": {
        "bg": (0, 0, 0), "surface": (0, 0, 0), "surface2": (24, 24, 24), "surface3": (60, 60, 60),
        "text": (255, 255, 255), "text2": (255, 255, 0), "text3": (220, 220, 220),
        "divider": (255, 255, 255), "scrim": (0, 0, 0, 200), "danger": (255, 80, 80),
        "ok": (0, 255, 120), "warn": (255, 220, 0), "on_accent": (0, 0, 0),
        "bar": (0, 0, 0, 255), "shade": (0, 0, 0, 250),
    },
}

# Built-in wallpapers are generated procedurally (no large image files on the SD card).
WALLPAPERS = {
    "builtin:aurora": ("Aurora", [(8, 8, 18), (24, 34, 92), (86, 44, 160)]),
    "builtin:midnight": ("Midnight", [(4, 4, 8), (14, 18, 40), (20, 30, 70)]),
    "builtin:electric": ("Electric", [(6, 10, 30), (20, 70, 200), (40, 140, 255)]),
    "builtin:violet": ("Violet", [(10, 6, 20), (60, 20, 110), (150, 70, 230)]),
    "builtin:charcoal": ("Charcoal", [(14, 14, 18), (30, 30, 38), (44, 44, 56)]),
    "builtin:sunrise": ("Sunrise", [(30, 10, 40), (160, 50, 90), (250, 150, 80)]),
    "builtin:forest": ("Forest", [(4, 16, 12), (14, 60, 44), (40, 140, 90)]),
    "builtin:paper": ("Paper", [(250, 250, 252), (232, 236, 246), (210, 220, 240)]),
}


class Theme:
    def __init__(self, mode="dark", accent="electric"):
        self.mode = mode if mode in MODES else "dark"
        c = dict(MODES[self.mode])
        self.accent = ACCENTS.get(accent, ACCENTS["electric"])[1]
        if self.mode == "contrast":
            self.accent = (255, 255, 0)
        c["accent"] = self.accent
        c["accent2"] = BRAND_PURPLE if accent != "purple" else BRAND_BLUE
        c["accent_soft"] = mix(self.accent, c["surface"], 0.75)
        c["accent_dim"] = mix(self.accent, c["bg"], 0.45)
        self.c = c
        self.dark = self.mode != "light"

    def __getitem__(self, k):
        return self.c[k]


def mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def lum(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def on_color(c):
    return (18, 18, 24) if lum(c) > 160 else (255, 255, 255)


def radial_glow(size, center, radius, color, alpha):
    """Smooth radial glow on a small alpha surface (scale it up afterwards).
    Concentric circles are written without blending, so each ring gets an exact
    alpha and the falloff is smooth."""
    import pygame
    s = pygame.Surface(size, pygame.SRCALPHA)
    r = max(2, int(radius))
    for i in range(r, 0, -1):
        f = 1.0 - i / float(r)
        pygame.draw.circle(s, (*color[:3], int(alpha * f * f)), center, i)
    return s
