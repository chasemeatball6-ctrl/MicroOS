"""Filesystem locations used by MicroOS.

On the device MicroOS runs as user ``mos``; everything user-specific lives in
that user's home. ``MOS_HOME`` can override the home directory (used by the
simulator and tests so they never touch a real home directory).
"""
import os

HOME = os.environ.get("MOS_HOME") or os.path.expanduser("~")
CONFIG_DIR = os.path.join(HOME, ".config", "microos")
DATA_DIR = os.path.join(HOME, ".local", "share", "microos")
CACHE_DIR = os.path.join(HOME, ".cache", "microos")

# Standard user folders (Part 12)
USER_DIRS = {
    "Downloads": os.path.join(HOME, "Downloads"),
    "Pictures": os.path.join(HOME, "Pictures"),
    "Videos": os.path.join(HOME, "Videos"),
    "Music": os.path.join(HOME, "Music"),
    "Documents": os.path.join(HOME, "Documents"),
    "Backups": os.path.join(HOME, "Backups"),
}
SCREENSHOTS = os.path.join(USER_DIRS["Pictures"], "Screenshots")
CAMERA_DIR = os.path.join(USER_DIRS["Pictures"], "Camera")

# System locations (exist only on the device image)
SYSTEM_ROOT = os.environ.get("MOS_SYSTEM_ROOT", "/usr/lib/microos")
STATE_DIR = os.environ.get("MOS_STATE_DIR", "/var/lib/microos")
RUN_DIR = os.environ.get("MOS_RUN_DIR", "/run/microos")
BOOT_DIR = os.environ.get("MOS_BOOT_DIR", "/boot/firmware")
PRIV_HELPER = os.path.join(SYSTEM_ROOT, "bin", "mos-priv")
MEDIA_DIR = "/media/mos"

PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(os.path.dirname(PACKAGE_DIR), "assets")
if not os.path.isdir(ASSETS):
    ASSETS = os.path.join(SYSTEM_ROOT, "assets")
WALLPAPERS = os.path.join(os.path.dirname(ASSETS), "wallpapers")


def ensure_dirs():
    for d in (CONFIG_DIR, DATA_DIR, CACHE_DIR, SCREENSHOTS, CAMERA_DIR, *USER_DIRS.values()):
        try:
            os.makedirs(d, exist_ok=True)
        except OSError:
            pass


def on_device():
    """True when running on the MicroOS image (not the simulator)."""
    return os.path.exists(os.path.join(SYSTEM_ROOT, "bin", "mos-session")) and not os.environ.get("MOS_SIMULATOR")
