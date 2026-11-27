"""MOS logo and full-screen system screens (Part 5 / Part 23).

Also writes pre-rendered raw framebuffer images of the boot / shutdown /
restart screens to /var/lib/microos/splash so the early-boot and
shutdown systemd services can show them with a simple `cat` before Python
is running (keeps the first visible frame within a second or two of the
kernel starting).
"""
import math
import os

import pygame

from .. import BOOT_TEXT, TAGLINE, VERSION_NAME, INIT_TEXT
from ..core import paths, log
from ..rotation import transform
from ..themes.palette import radial_glow, BRAND_BLUE, BRAND_PURPLE, BRAND_BLACK, mix

L = log.get("screens")
_logo_cache = {}


def logo(size):
    """The MOS symbol: a gradient ring holding a stylised 'M' made of two peaks."""
    s = _logo_cache.get(size)
    if s is not None:
        return s
    k = 4
    big = size * k
    surf = pygame.Surface((big, big), pygame.SRCALPHA)
    c = big / 2.0
    r = big * 0.46
    w = max(2, int(big * 0.07))
    # gradient ring: diagonal blue->purple gradient masked by a clean annulus (no arc seams)
    grad = pygame.transform.smoothscale(_gradient_square(), (big, big))
    ring = pygame.Surface((big, big), pygame.SRCALPHA)
    pygame.draw.circle(ring, (255, 255, 255, 255), (c, c), r + w / 2.0)
    pygame.draw.circle(ring, (0, 0, 0, 0), (c, c), r - w / 2.0)
    grad.blit(ring, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(grad, (0, 0))
    pts = [(-0.42, 0.30), (-0.42, -0.26), (0.0, 0.16), (0.42, -0.26), (0.42, 0.30)]
    pts = [(c + x * big * 0.5 * 0.95, c + y * big * 0.5 * 0.95) for x, y in pts]
    lw = max(2, int(big * 0.085))
    for i in range(len(pts) - 1):
        col = mix(BRAND_BLUE, BRAND_PURPLE, i / 3.0)
        pygame.draw.line(surf, col, pts[i], pts[i + 1], lw)
        pygame.draw.circle(surf, col, pts[i], lw / 2)
    pygame.draw.circle(surf, BRAND_PURPLE, pts[-1], lw / 2)
    pygame.draw.circle(surf, (255, 255, 255), (c, c - big * 0.27), big * 0.05)
    s = pygame.transform.smoothscale(surf, (size, size))
    _logo_cache[size] = s
    return s


def _gradient_square():
    g = pygame.Surface((16, 16), pygame.SRCALPHA)
    for y in range(16):
        for x in range(16):
            t = (x + (15 - y)) / 30.0
            g.set_at((x, y), (*mix(BRAND_PURPLE, BRAND_BLUE, t), 255))
    return g


SCREENS = {
    "boot": (BOOT_TEXT, TAGLINE, None),
    "shutdown": ("Shutting down", "Wait until the screen goes dark before removing power.", None),
    "restart": ("Restarting", "MicroOS will be back in a moment.", None),
    "recovery": ("MOS Recovery", "Starting the recovery environment…", (250, 180, 40)),
    "update": ("Installing update", "Do not remove power.", None),
    "error": ("Something went wrong", "MicroOS will try to restart. If this repeats, recovery mode starts automatically.",
              (248, 82, 82)),
}


def render_screen(surf, metrics, text, kind, progress=None, detail=""):
    title, sub, color = SCREENS[kind]
    W, H = surf.get_size()
    surf.fill(BRAND_BLACK)
    # subtle radial glow
    gw, gh = max(16, W // 6), max(16, H // 6)
    glow = radial_glow((gw, gh), (gw // 2, int(gh * 0.42)), min(gw, gh) * 0.6, mix(BRAND_BLUE, BRAND_PURPLE, 0.5), 90)
    surf.blit(pygame.transform.smoothscale(glow, (W, H)), (0, 0))
    d = metrics.dp
    lsz = int(min(W, H) * 0.28)
    lg = logo(lsz)
    cy = int(H * 0.42)
    surf.blit(lg, lg.get_rect(center=(W // 2, cy)))
    big = metrics.sp(26 if kind == "boot" else 18)
    t1 = text.render(title, big, color or (245, 246, 250), True)
    surf.blit(t1, t1.get_rect(midtop=(W // 2, cy + lsz // 2 + d(14))))
    t2 = text.render(sub if len(sub) < 60 or W > 600 else sub[:58] + "…", metrics.sp(11), (150, 156, 180))
    surf.blit(t2, t2.get_rect(midtop=(W // 2, cy + lsz // 2 + d(18) + t1.get_height())))
    if progress is not None:
        bw = int(min(W * 0.5, d(220)))
        bar = pygame.Rect(W // 2 - bw // 2, H - d(48), bw, d(4))
        pygame.draw.rect(surf, (40, 40, 56), bar, border_radius=bar.h)
        if progress < 0:  # indeterminate
            pass
        else:
            pygame.draw.rect(surf, BRAND_BLUE, (bar.x, bar.y, max(bar.h, int(bw * progress)), bar.h), border_radius=bar.h)
    if detail:
        t3 = text.render(detail, metrics.sp(10), (110, 116, 140))
        surf.blit(t3, t3.get_rect(midbottom=(W // 2, H - d(14))))


def draw_system_screen(shell, kind):
    render_screen(shell.canvas, shell.metrics, shell.text, kind, detail=VERSION_NAME)


def save_boot_splash(shell):
    """Write raw framebuffer splash images matching the current display mode."""
    be = shell.backend
    if be.name != "fb":
        return
    out_dir = os.path.join(paths.STATE_DIR, "splash")
    try:
        os.makedirs(out_dir, exist_ok=True)
        surf = pygame.Surface(shell.canvas.get_size())
        info = be.info
        for kind in ("boot", "shutdown", "restart"):
            render_screen(surf, shell.metrics, shell.text, kind,
                          detail=INIT_TEXT if kind == "boot" else VERSION_NAME)
            rot = transform.rotate_surface(surf, shell.rotation)
            fb = be.fbsurf.copy()
            fb.blit(rot, (0, 0))
            buf = fb.get_buffer().raw
            pitch = fb.get_pitch()
            stride = info["stride"]
            name = "%s.raw" % kind
            with open(os.path.join(out_dir, name + ".tmp"), "wb") as f:
                if pitch == stride:
                    f.write(buf[:stride * info["h"]])
                else:
                    rb = be.row_bytes
                    for y in range(info["h"]):
                        f.write(buf[y * pitch:y * pitch + rb] + b"\0" * (stride - rb))
            os.replace(os.path.join(out_dir, name + ".tmp"), os.path.join(out_dir, name))
        with open(os.path.join(out_dir, "target"), "w") as f:
            f.write("%s %d %d %d\n" % (os.path.basename(be.dev), info["w"], info["h"], info["bpp"]))
    except OSError as e:
        L.info("splash not saved: %s", e)
