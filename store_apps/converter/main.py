"""Unit Converter - offline unit conversions."""
import pygame

from microos.launcher.appbase import App as BaseApp
from microos.launcher.dialogs import Choice

UNITS = {
    "Length": {"mm": 0.001, "cm": 0.01, "m": 1, "km": 1000, "in": 0.0254, "ft": 0.3048, "yd": 0.9144, "mi": 1609.344},
    "Weight": {"mg": 1e-6, "g": 0.001, "kg": 1, "t": 1000, "oz": 0.028349523125, "lb": 0.45359237, "st": 6.35029318},
    "Temperature": {"°C": "c", "°F": "f", "K": "k"},
    "Volume": {"ml": 0.001, "l": 1, "m³": 1000, "tsp": 0.00492892, "tbsp": 0.0147868, "cup": 0.2365882, "gal (US)": 3.785411784,
               "gal (UK)": 4.54609},
    "Area": {"cm²": 1e-4, "m²": 1, "ha": 1e4, "km²": 1e6, "ft²": 0.09290304, "acre": 4046.8564224},
    "Speed": {"m/s": 1, "km/h": 1 / 3.6, "mph": 0.44704, "knot": 0.514444},
    "Data": {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3, "TB": 1024 ** 4, "bit": 0.125},
}


def convert(cat, v, a, b):
    u = UNITS[cat]
    if cat == "Temperature":
        c = {"c": v, "f": (v - 32) * 5 / 9, "k": v - 273.15}[u[a]]
        return {"c": c, "f": c * 9 / 5 + 32, "k": c + 273.15}[u[b]]
    return v * u[a] / u[b]


def fmt(x):
    if x == 0:
        return "0"
    if abs(x) >= 1e9 or abs(x) < 1e-4:
        return "%.6g" % x
    return ("%.6f" % x).rstrip("0").rstrip(".")


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.cat = "Length"
        self.a, self.b = "m", "ft"
        self.value = "1"

    def draw(self, ui, rect):
        t = ui.t
        content, _ = self.header(ui, rect, "Unit Converter")
        x = content.x + ui.dp(8)
        y = content.y
        w = content.w - ui.dp(16)
        cats = list(UNITS)
        cw = max(ui.chip_width(c) for c in cats)
        off = ui.scroll_begin("conv:cats", pygame.Rect(x, y, w, ui.dp(32)), len(cats) * (cw + ui.dp(6)), "x")
        for i, c in enumerate(cats):
            if ui.chip("conv:c:" + c, (x + i * (cw + ui.dp(6)) - off, y, cw, ui.dp(32)), c, c == self.cat):
                self.cat = c
                keys = list(UNITS[c])
                self.a, self.b = keys[0], keys[1]
        ui.scroll_end("conv:cats", len(cats) * (cw + ui.dp(6)))
        y += ui.dp(44)
        self.value, _ = ui.text_field("conv:v", (x, y, w - ui.dp(120), ui.dp(44)), self.value, "Value", size=18)
        if ui.button("conv:a", (x + w - ui.dp(112), y, ui.dp(112), ui.dp(44)), self.a, "tonal"):
            self.shell.dialog(Choice("From", [(k, k) for k in UNITS[self.cat]], self.a, lambda v: setattr(self, "a", v)))
        y += ui.dp(56)
        if ui.icon_button("conv:swap", (x + w // 2, y + ui.dp(14)), "convert", 40):
            self.a, self.b = self.b, self.a
        y += ui.dp(36)
        try:
            res = fmt(convert(self.cat, float(self.value.replace(",", ".")), self.a, self.b))
        except ValueError:
            res = "-"
        r = pygame.Rect(x, y, w - ui.dp(120), ui.dp(52))
        ui.card(r, t["surface2"], 12)
        ui.label(res, r.x + ui.dp(12), r.centery, 22, t["accent"], True, anchor="ml", maxw=r.w - ui.dp(20))
        if ui.button("conv:b", (x + w - ui.dp(112), y + ui.dp(4), ui.dp(112), ui.dp(44)), self.b, "tonal"):
            self.shell.dialog(Choice("To", [(k, k) for k in UNITS[self.cat]], self.b, lambda v: setattr(self, "b", v)))
