"""Wallpapers: procedural gradients (no image files needed) or user images,
rendered once per size/orientation and cached."""
import os

import pygame

from ..themes.palette import WALLPAPERS, mix, radial_glow

_cache = {}


def clear_cache():
    _cache.clear()


def render(key, size):
    w, h = size
    if key.startswith("file:"):
        path = key[5:]
        try:
            img = pygame.image.load(path)
            iw, ih = img.get_size()
            s = max(w / float(iw), h / float(ih))
            img = pygame.transform.smoothscale(img, (max(1, int(iw * s)), max(1, int(ih * s))))
            out = pygame.Surface(size)
            out.blit(img, ((w - img.get_width()) // 2, (h - img.get_height()) // 2))
            return out
        except (pygame.error, OSError, FileNotFoundError):
            key = "builtin:aurora"
    _, stops = WALLPAPERS.get(key, WALLPAPERS["builtin:aurora"])
    # vertical gradient through the stops, rendered tiny then scaled
    gh = 64
    g = pygame.Surface((2, gh))
    for y in range(gh):
        t = y / float(gh - 1)
        if t < 0.5:
            c = mix(stops[0], stops[1], t * 2)
        else:
            c = mix(stops[1], stops[2], (t - 0.5) * 2)
        g.set_at((0, y), c)
        g.set_at((1, y), c)
    out = pygame.transform.smoothscale(g, size)
    # soft glows
    lw, lh = max(16, w // 6), max(16, h // 6)
    g1 = radial_glow((lw, lh), (int(lw * 0.85), int(lh * 0.15)), max(lw, lh) * 0.6, stops[2], 110)
    g2 = radial_glow((lw, lh), (int(lw * 0.1), int(lh * 0.85)), max(lw, lh) * 0.5, stops[1], 90)
    g1.blit(g2, (0, 0))
    out.blit(pygame.transform.smoothscale(g1, size), (0, 0))
    return out


def get(shell, size=None):
    size = size or shell.canvas.get_size()
    key = shell.settings["theme.wallpaper"]
    if shell.safe_mode:
        key = "builtin:charcoal"
    ck = (key, size)
    s = _cache.get(ck)
    if s is None:
        if len(_cache) > 3:
            _cache.clear()
        s = render(key, size)
        _cache[ck] = s
    return s


def draw(shell, ui, rect):
    ui.surf.blit(get(shell), (0, 0))


def thumbnail(key, size):
    return render(key, size)


def list_all():
    items = [(k, v[0]) for k, v in WALLPAPERS.items()]
    from ..core import paths
    for d in (paths.WALLPAPERS, os.path.join(paths.USER_DIRS["Pictures"], "Wallpapers")):
        if os.path.isdir(d):
            for f in sorted(os.listdir(d)):
                if f.lower().endswith((".png", ".jpg", ".jpeg", ".bmp")):
                    items.append(("file:" + os.path.join(d, f), os.path.splitext(f)[0]))
    return items
