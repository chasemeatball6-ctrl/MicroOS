"""Display backends (Part 3).

FBBackend      writes frames straight into a Linux framebuffer (/dev/fbN).
               Works for HDMI, DSI and SPI panels (vc4-kms fbdev emulation,
               tinydrm/panel-mipi-dbi, legacy fbtft) - the default on device.
SDLBackend     SDL2 KMS/DRM fullscreen (optional) or a desktop window
               (simulator).
HeadlessBackend keeps frames in memory - automated tests and screenshots.

Every backend receives the *logical* canvas plus the rotation, rotates it
into the panel's native orientation and presents it.
"""
import fcntl
import mmap
import os

import pygame

from ..core import log, util
from ..rotation import transform

L = log.get("display")

FBIOBLANK = 0x4611
FB_BLANK_UNBLANK = 0
FB_BLANK_POWERDOWN = 4
FBIOGET_VSCREENINFO = 0x4600
KDSETMODE = 0x4B3A
KD_TEXT = 0
KD_GRAPHICS = 1


def init_pygame_headless():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy" if os.environ.get("MOS_SIMULATOR") else "alsa")
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))


class Backend:
    name = "base"
    size = (480, 320)
    can_blank = False
    soft_cursor = True

    def present(self, canvas, rotation):
        raise NotImplementedError

    # partial updates (rotation 0): backends that can do it set supports_rects
    supports_rects = False

    def present_rects(self, canvas, rects):
        self.present(canvas, 0)

    def blank(self, off):
        pass

    def poll_resize(self):
        """Return a new physical size if the display mode changed, else None."""
        return None

    def close(self):
        pass


class HeadlessBackend(Backend):
    name = "headless"

    def __init__(self, size):
        init_pygame_headless()
        self.size = tuple(size)
        self.frame = pygame.Surface(self.size)
        self.blanked = False

    supports_rects = True

    def present(self, canvas, rotation):
        self.frame = transform.rotate_surface(canvas, rotation).copy()

    def present_rects(self, canvas, rects):
        if getattr(self, "frame", None) is None or self.frame.get_size() != canvas.get_size():
            return self.present(canvas, 0)
        for r in rects:
            self.frame.blit(canvas, r, r)

    def blank(self, off):
        self.blanked = off


def fb_var_info(fd):
    """Pixel layout from the kernel (struct fb_var_screeninfo): offsets/lengths of R, G, B and pan offset."""
    import struct
    buf = fcntl.ioctl(fd, FBIOGET_VSCREENINFO, bytes(160))
    v = struct.unpack("20I", buf[:80])
    return {"xoffset": v[4], "yoffset": v[5], "bpp": v[6],
            "red": (v[8], v[9]), "green": (v[11], v[12]), "blue": (v[14], v[15]), "transp": (v[17], v[18])}


def masks_from_var(var):
    def m(off_len):
        off, ln = off_len
        return ((1 << ln) - 1) << off if ln else 0
    return m(var["red"]), m(var["green"]), m(var["blue"]), 0


def fb_info(fbdev):
    name = os.path.basename(fbdev)
    sysd = "/sys/class/graphics/%s" % name
    vs = util.read_file(sysd + "/virtual_size", "")
    bpp = int(util.read_file(sysd + "/bits_per_pixel", "16") or 16)
    stride = int(util.read_file(sysd + "/stride", "0") or 0)
    drv = util.read_file(sysd + "/name", "")
    if not vs:
        raise OSError("no sysfs info for %s" % fbdev)
    w, h = (int(v) for v in vs.split(","))
    return {"w": w, "h": h, "bpp": bpp, "stride": stride or w * bpp // 8, "driver": drv}


class FBBackend(Backend):
    name = "fb"
    can_blank = True
    supports_rects = True

    def __init__(self, fbdev="/dev/fb0"):
        init_pygame_headless()
        self.dev = fbdev
        self._open()
        self._tty_graphics(True)

    def _open(self):
        info = fb_info(self.dev)
        self.info = info
        # some drivers report a virtual height of 2x for page flipping
        self.size = (info["w"], info["h"])
        bpp = info["bpp"]
        if bpp == 16:
            masks = (0xF800, 0x07E0, 0x001F, 0)
        elif bpp == 24:
            masks = (0xFF0000, 0x00FF00, 0x0000FF, 0)
        else:
            bpp = 32
            masks = (0xFF0000, 0x00FF00, 0x0000FF, 0)
        self.fd = os.open(self.dev, os.O_RDWR)
        self.base = 0
        try:
            var = fb_var_info(self.fd)
            if var["bpp"] in (16, 24, 32) and var["red"][1] and var["green"][1] and var["blue"][1]:
                bpp = var["bpp"]
                masks = masks_from_var(var)
            self.base = var["yoffset"] * info["stride"] + var["xoffset"] * bpp // 8
            info["layout"] = "R%d:%d G%d:%d B%d:%d" % (var["red"] + var["green"] + var["blue"])
        except OSError as e:
            L.warning("FBIOGET_VSCREENINFO failed (%s) - assuming standard pixel layout", e)
        self.fbsurf = pygame.Surface(self.size, 0, bpp, masks)
        self.length = info["stride"] * info["h"]
        self.mm = mmap.mmap(self.fd, self.base + self.length, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE)
        self.row_bytes = info["w"] * bpp // 8
        # Fast path: a pygame surface that *is* the framebuffer memory, so presenting a
        # frame is a single SDL blit (one copy) instead of surface -> bytes -> mmap.
        self.direct = None
        self.view = None
        if bpp == 32 and info["stride"] == info["w"] * 4 and tuple(masks[:3]) == (0xFF0000, 0x00FF00, 0x0000FF):
            try:
                self.view = memoryview(self.mm)[self.base:self.base + self.length]
                self.direct = pygame.image.frombuffer(self.view, self.size, "BGRA")
            except (ValueError, TypeError, pygame.error) as e:
                L.info("direct framebuffer surface unavailable (%s)", e)
                self.direct = None
        L.info("framebuffer %s %dx%d %dbpp stride %d %s (%s)", self.dev, info["w"], info["h"],
               bpp, info["stride"], info.get("layout", ""), info["driver"])

    def _tty_graphics(self, on):
        # stop the text console from drawing over the UI
        try:
            fd = os.open("/dev/tty", os.O_RDWR)
            fcntl.ioctl(fd, KDSETMODE, KD_GRAPHICS if on else KD_TEXT)
            os.close(fd)
        except OSError:
            pass

    def present(self, canvas, rotation):
        rot = transform.rotate_surface(canvas, rotation)
        if self.direct is not None:
            self.direct.blit(rot, (0, 0))
            return
        self.fbsurf.blit(rot, (0, 0))
        self._copy_rows(0, self.size[1], 0, self.size[0])

    def present_rects(self, canvas, rects):
        """Update only some rectangles (rotation 0 only) - used for mouse-pointer-only frames."""
        for r in rects:
            r = pygame.Rect(r).clip(canvas.get_rect())
            if not r.w or not r.h:
                continue
            if self.direct is not None:
                self.direct.blit(canvas, r, r)
            else:
                self.fbsurf.blit(canvas, r, r)
                self._copy_rows(r.y, r.bottom, r.x, r.right)

    def _copy_rows(self, y0, y1, x0, x1):
        bpp = self.fbsurf.get_bytesize()
        pitch = self.fbsurf.get_pitch()
        stride = self.info["stride"]
        view = self.fbsurf.get_view("1")
        try:
            buf = memoryview(view).cast("B")
            if pitch == stride and x0 == 0 and x1 == self.size[0]:
                a, b = y0 * pitch, y1 * pitch
                self.mm[self.base + a:self.base + b] = buf[a:b]
            else:
                bx0, bx1 = x0 * bpp, x1 * bpp
                for y in range(y0, y1):
                    o = self.base + y * stride
                    self.mm[o + bx0:o + bx1] = buf[y * pitch + bx0:y * pitch + bx1]
        finally:
            del view

    def blank(self, off):
        try:
            fcntl.ioctl(self.fd, FBIOBLANK, FB_BLANK_POWERDOWN if off else FB_BLANK_UNBLANK)
        except OSError as e:
            L.debug("blank unsupported: %s", e)

    def poll_resize(self):
        try:
            info = fb_info(self.dev)
        except OSError:
            return None
        if (info["w"], info["h"], info["bpp"]) != (self.info["w"], self.info["h"], self.info["bpp"]):
            L.info("display mode changed -> %dx%d", info["w"], info["h"])
            self.close(keep_tty=True)
            self._open()
            return self.size
        return None

    def close(self, keep_tty=False):
        self.direct = None
        if self.view is not None:
            try:
                self.view.release()
            except ValueError:
                pass
            self.view = None
        try:
            self.mm.close()
            os.close(self.fd)
        except (OSError, ValueError, AttributeError):
            pass
        if not keep_tty:
            self._tty_graphics(False)


class SDLBackend(Backend):
    """SDL window (simulator) or SDL kmsdrm fullscreen."""

    def __init__(self, size=None, driver=None, fullscreen=False):
        if driver:
            os.environ["SDL_VIDEODRIVER"] = driver
        pygame.display.init()
        pygame.font.init()
        flags = pygame.FULLSCREEN if fullscreen else 0
        if fullscreen and not size:
            info = pygame.display.Info()
            size = (info.current_w, info.current_h)
        self.screen = pygame.display.set_mode(size or (480, 320), flags)
        self.size = self.screen.get_size()
        self.name = "sdl-" + pygame.display.get_driver()
        pygame.display.set_caption("MicroOS Simulator")
        pygame.mouse.set_visible(not fullscreen)
        self.soft_cursor = fullscreen

    supports_rects = True

    def present(self, canvas, rotation):
        self.screen.blit(transform.rotate_surface(canvas, rotation), (0, 0))
        pygame.display.flip()

    def present_rects(self, canvas, rects):
        for r in rects:
            self.screen.blit(canvas, r, r)
        pygame.display.update(rects)


def pick_framebuffer(pref="auto"):
    """Choose the framebuffer: an explicitly configured one, else a small SPI/DSI panel, else fb0."""
    if pref and pref != "auto":
        return pref
    cands = sorted(d for d in os.listdir("/dev") if d.startswith("fb") and d[2:].isdigit()) \
        if os.path.isdir("/dev") else []
    panel_hints = ("ili", "st77", "hx8357", "mi0283", "mipi-dbi", "fb_", "ssd", "panel", "dsi", "tft")
    for d in cands:
        drv = util.read_file("/sys/class/graphics/%s/name" % d, "").lower()
        if any(h in drv for h in panel_hints) and d != "fb0":
            return "/dev/" + d
    return "/dev/" + cands[0] if cands else None


def create(kind="auto", size=None, fbdev="auto"):
    if kind == "headless":
        return HeadlessBackend(size or (480, 320))
    if kind == "window":
        return SDLBackend(size=size or (480, 320))
    if kind == "kmsdrm":
        return SDLBackend(driver="kmsdrm", fullscreen=True)
    if kind in ("auto", "fb"):
        dev = pick_framebuffer(fbdev)
        if dev:
            try:
                return FBBackend(dev)
            except OSError as e:
                L.error("framebuffer %s unusable: %s", dev, e)
        if kind == "fb":
            raise RuntimeError("no usable framebuffer")
        try:
            return SDLBackend(driver="kmsdrm", fullscreen=True)
        except pygame.error as e:
            L.error("kmsdrm unavailable: %s", e)
    raise RuntimeError("no display backend available")
