"""Logging: stderr (captured by journald on the device) plus a small rotating file."""
import logging
import logging.handlers
import os

from . import paths

_configured = False


def setup(level=logging.INFO):
    global _configured
    if _configured:
        return
    _configured = True
    root = logging.getLogger()
    root.setLevel(level)
    fmt = logging.Formatter("%(asctime)s %(levelname).1s %(name)s: %(message)s", "%H:%M:%S")
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    root.addHandler(sh)
    try:
        os.makedirs(paths.DATA_DIR, exist_ok=True)
        fh = logging.handlers.RotatingFileHandler(
            os.path.join(paths.DATA_DIR, "microos.log"), maxBytes=256 * 1024, backupCount=2)
        fh.setFormatter(fmt)
        root.addHandler(fh)
    except OSError:
        pass


def get(name):
    return logging.getLogger("mos." + name)
