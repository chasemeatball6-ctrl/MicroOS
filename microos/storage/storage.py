"""Storage: SD card usage, USB drive detection, mounting and safe removal (Part 12)."""
import glob
import json
import os
import shutil

from ..core import util, priv, paths, log

L = log.get("storage")

# Paths the file manager will never delete or rename (Part 12)
PROTECTED = {"/", "/bin", "/boot", "/boot/firmware", "/dev", "/etc", "/lib", "/proc", "/root", "/run",
             "/sbin", "/sys", "/usr", "/var", "/home", "/media", "/mnt", "/opt", "/srv", "/tmp"}


def is_protected(path):
    p = os.path.realpath(path)
    if p in PROTECTED or p == os.path.realpath(paths.HOME):
        return True
    if p in {os.path.realpath(d) for d in paths.USER_DIRS.values()}:
        return True
    for root in ("/usr", "/etc", "/boot", "/bin", "/sbin", "/lib", "/var/lib", "/proc", "/sys", "/dev"):
        if p == root or p.startswith(root + "/"):
            return True
    if p.startswith(os.path.realpath(paths.CONFIG_DIR)):
        return True
    return False


def usage(path="/"):
    try:
        u = shutil.disk_usage(path)
        return {"total": u.total, "used": u.used, "free": u.free}
    except OSError:
        return {"total": 0, "used": 0, "free": 0}


def sd_info():
    info = {"model": "microSD card", "size": 0}
    size = util.read_file("/sys/block/mmcblk0/size", "0")
    if size.isdigit():
        info["size"] = int(size) * 512
    name = util.read_file("/sys/block/mmcblk0/device/name", "")
    if name:
        info["model"] = name
    info["manfid"] = util.read_file("/sys/block/mmcblk0/device/manfid", "")
    return info


def usb_partitions():
    """Removable USB block devices and their partitions via lsblk JSON."""
    rc, out, _ = util.run(["lsblk", "-J", "-b", "-o", "NAME,SIZE,TYPE,FSTYPE,LABEL,MOUNTPOINT,TRAN,RM,MODEL"], timeout=5)
    res = []
    if rc != 0:
        return res
    try:
        data = json.loads(out)
    except ValueError:
        return res
    for dev in data.get("blockdevices", []):
        if dev.get("tran") != "usb":
            continue
        parts = dev.get("children") or [dev]
        for p in parts:
            if not p.get("fstype"):
                continue
            res.append({"disk": dev["name"], "name": p["name"], "size": int(p.get("size") or 0),
                        "fstype": p.get("fstype"), "label": p.get("label") or dev.get("model") or p["name"],
                        "mount": p.get("mountpoint")})
    return res


def usb_block_names():
    return sorted(os.path.basename(p) for p in glob.glob("/sys/block/sd*"))


def mount(part):
    rc, out, err = priv.call("mount", part)
    return rc == 0, (out or err).strip()


def unmount(part):
    rc, out, err = priv.call("umount", part)
    return rc == 0, (out or err).strip()


def eject(disk):
    rc, out, err = priv.call("eject", disk)
    return rc == 0, (out or err).strip()


def mounted_media():
    res = []
    if os.path.isdir(paths.MEDIA_DIR):
        for n in sorted(os.listdir(paths.MEDIA_DIR)):
            p = os.path.join(paths.MEDIA_DIR, n)
            if os.path.ismount(p):
                res.append(p)
    return res


def category_sizes():
    out = {}
    for name, d in paths.USER_DIRS.items():
        out[name] = util.dir_size(d) if os.path.isdir(d) else 0
    out["App data"] = util.dir_size(paths.DATA_DIR) + util.dir_size(paths.CACHE_DIR)
    return out


def clear_cache():
    n = util.dir_size(paths.CACHE_DIR)
    shutil.rmtree(paths.CACHE_DIR, ignore_errors=True)
    os.makedirs(paths.CACHE_DIR, exist_ok=True)
    return n
