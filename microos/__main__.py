"""Entry point:  python3 -m microos [options]

On the device this is started by /usr/lib/microos/bin/mos-session (from
microos.service).  On a PC it runs as a simulator window:

    python3 -m microos --backend window --size 480x320
    python3 -m microos --backend window --size 320x480 --rotate 90
"""
import argparse
import os
import sys


def fast_pygame_import():
    """pygame imports numpy (for its optional surfarray module) and pkg_resources (to find its data
    files) at start-up if they are installed - about 0.17 s here and >1 s on a Pi Zero 2 W, plus RAM.
    MicroOS uses neither: hide them while pygame loads (pygame then skips surfarray and finds its
    files by path), and un-hide them afterwards so a store app can still import numpy itself."""
    if "pygame" in sys.modules:
        return
    hidden = [m for m in ("numpy", "pkg_resources") if m not in sys.modules]
    for m in hidden:
        sys.modules[m] = None
    try:
        import pygame  # noqa: F401
    except ImportError:
        pass
    finally:
        for m in hidden:
            if sys.modules.get(m, 0) is None:
                del sys.modules[m]


def main(argv=None):
    fast_pygame_import()
    p = argparse.ArgumentParser(prog="microos")
    p.add_argument("--backend", default=os.environ.get("MOS_BACKEND", "auto"),
                   choices=["auto", "fb", "kmsdrm", "window", "headless"])
    p.add_argument("--size", default=None, help="WxH for window/headless backends")
    p.add_argument("--rotate", type=int, default=None, help="override rotation (0/90/180/270)")
    p.add_argument("--mode", default=os.environ.get("MOS_MODE", "normal"),
                   choices=["normal", "safe", "firstboot", "recovery"])
    p.add_argument("--home", default=None, help="use this directory as the user home (simulator)")
    p.add_argument("--debug", action="store_true")
    a = p.parse_args(argv)
    if a.home:
        os.environ["MOS_HOME"] = a.home
    if a.backend in ("window", "headless"):
        os.environ.setdefault("MOS_SIMULATOR", "1")
    import logging
    from .core import log
    log.setup(logging.DEBUG if a.debug else logging.INFO)
    size = tuple(int(v) for v in a.size.lower().split("x")) if a.size else None
    if a.mode == "recovery":
        from .recovery.gui import run_recovery
        return run_recovery(a.backend, size)
    from .core.config import Settings
    settings = Settings()
    if a.rotate is not None:
        settings.data["display.rotation"] = a.rotate % 360
    tz = settings["device.timezone"]
    if tz and not os.environ.get("TZ"):
        os.environ["TZ"] = tz
        try:
            import time
            time.tzset()
        except AttributeError:
            pass
    from .launcher.shell import Shell
    shell = Shell(a.backend, size, a.mode, settings)
    try:
        return shell.run() or 0
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
