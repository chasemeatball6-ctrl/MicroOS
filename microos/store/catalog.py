"""MOS App Store back end.

Three sources of apps:

* **Built-in catalog** - app folders shipped read-only inside the image
  (``/usr/lib/microos/current/store_apps/<id>``). Installing copies the
  folder to ~/.local/share/microos/apps/<id>. Works offline.
* **Local packages** - ``.mosapp`` files (zip: manifest.json + main.py [+ icon.png])
  in Downloads or on a USB drive. This is how you put your own programs on
  MicroOS: copy the file over (USB stick, or File Sharing upload) and install it.
* **Online catalog** (optional) - a JSON index URL set in the Store's settings:
  {"apps": [{"id", "name", "version", "description", "category", "glyph",
             "url": "https://.../x.mosapp", "sha256": "..."}]}

Installed apps run inside MicroOS with the user's permissions.
"""
import hashlib
import json
import os
import re
import shutil
import tempfile
import urllib.request
import zipfile

from ..core import paths
from ..applications import registry

ID_RE = re.compile(r"^[a-z][a-z0-9_]{2,31}$")


def catalog_dir():
    for d in (os.path.join(os.path.dirname(paths.PACKAGE_DIR), "store_apps"),
              os.path.join(paths.PACKAGE_DIR, "store_apps"),
              os.path.join(paths.SYSTEM_ROOT, "current", "store_apps")):
        if os.path.isdir(d):
            return d
    return None


def vtuple(v):
    out = []
    for p in str(v).split("."):
        out.append(int(p) if p.isdigit() else 0)
    return tuple(out + [0] * 3)[:3]


def validate_manifest(m, files):
    aid = m.get("id", "")
    if not ID_RE.match(aid):
        raise ValueError("invalid app id %r (use 3-32 lowercase letters, digits, _)" % aid)
    if aid in {a.id for a in registry.BUILTIN}:
        raise ValueError("the id %r belongs to a system app" % aid)
    if not m.get("name"):
        raise ValueError("manifest has no name")
    mod = m.get("module", "main")
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", mod) or mod + ".py" not in files:
        raise ValueError("module %s.py is missing" % mod)
    return aid


def _read_manifest(folder):
    with open(os.path.join(folder, "manifest.json")) as f:
        return json.load(f)


def list_catalog():
    d = catalog_dir()
    out = []
    if not d:
        return out
    for name in sorted(os.listdir(d)):
        folder = os.path.join(d, name)
        try:
            m = _read_manifest(folder)
            m["_path"] = folder
            m["_source"] = "catalog"
            out.append(m)
        except (OSError, ValueError):
            continue
    return out


def installed():
    """{id: manifest} of installed third-party apps."""
    res = {}
    d = registry.user_apps_dir()
    if os.path.isdir(d):
        for name in os.listdir(d):
            try:
                m = _read_manifest(os.path.join(d, name))
                res[m["id"]] = m
            except (OSError, ValueError, KeyError):
                pass
    return res


def local_packages():
    roots = [paths.USER_DIRS["Downloads"], paths.USER_DIRS["Documents"]]
    if os.path.isdir(paths.MEDIA_DIR):
        roots += [os.path.join(paths.MEDIA_DIR, x) for x in os.listdir(paths.MEDIA_DIR)]
    out = []
    for r in roots:
        try:
            for fn in sorted(os.listdir(r)):
                if fn.lower().endswith(".mosapp"):
                    p = os.path.join(r, fn)
                    try:
                        with zipfile.ZipFile(p) as z:
                            m = json.loads(z.read("manifest.json").decode())
                    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
                        m = {"id": "?", "name": fn, "description": "Not a valid MicroOS app package"}
                    m["_path"] = p
                    m["_source"] = "file"
                    out.append(m)
        except OSError:
            pass
    return out


def _activate(staging, aid):
    dest = os.path.join(registry.user_apps_dir(), aid)
    old = dest + ".old"
    shutil.rmtree(old, ignore_errors=True)
    if os.path.isdir(dest):
        os.rename(dest, old)
    os.rename(staging, dest)
    shutil.rmtree(old, ignore_errors=True)
    return dest


def install_folder(folder):
    m = _read_manifest(folder)
    files = set(os.listdir(folder))
    aid = validate_manifest(m, files)
    os.makedirs(registry.user_apps_dir(), exist_ok=True)
    staging = os.path.join(registry.user_apps_dir(), "." + aid + ".new")
    shutil.rmtree(staging, ignore_errors=True)
    shutil.copytree(folder, staging, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    _activate(staging, aid)
    return m


def install_package(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "manifest.json" not in names:
            raise ValueError("manifest.json missing - not a MicroOS app")
        for n in names:
            info = z.getinfo(n)
            if n.startswith("/") or ".." in n.split("/") or (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("unsafe file in package: %s" % n)
        if sum(i.file_size for i in z.infolist()) > 50 * 1024 * 1024:
            raise ValueError("package is larger than 50 MB")
        m = json.loads(z.read("manifest.json").decode())
        aid = validate_manifest(m, {n for n in names if "/" not in n})
        os.makedirs(registry.user_apps_dir(), exist_ok=True)
        staging = os.path.join(registry.user_apps_dir(), "." + aid + ".new")
        shutil.rmtree(staging, ignore_errors=True)
        os.makedirs(staging)
        z.extractall(staging)
    _activate(staging, aid)
    return m


def uninstall(aid):
    if not ID_RE.match(aid or ""):
        raise ValueError("invalid id")
    shutil.rmtree(os.path.join(registry.user_apps_dir(), aid), ignore_errors=True)
    shutil.rmtree(os.path.join(paths.DATA_DIR, "appdata", aid), ignore_errors=True)


def app_data_dir(aid):
    """Private folder an installed app may use for its own files."""
    d = os.path.join(paths.DATA_DIR, "appdata", aid)
    os.makedirs(d, exist_ok=True)
    return d


def fetch_online(url):
    req = urllib.request.Request(url, headers={"User-Agent": "MicroOS-Store/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        idx = json.loads(r.read(2 * 1024 * 1024).decode())
    out = []
    for a in idx.get("apps", []):
        if ID_RE.match(a.get("id", "")) and a.get("url", "").startswith("https://"):
            a["_source"] = "online"
            out.append(a)
    return out


def install_online(entry):
    req = urllib.request.Request(entry["url"], headers={"User-Agent": "MicroOS-Store/1.0"})
    fd, tmp = tempfile.mkstemp(suffix=".mosapp", dir=paths.CACHE_DIR if os.path.isdir(paths.CACHE_DIR) else None)
    os.close(fd)
    try:
        h = hashlib.sha256()
        with urllib.request.urlopen(req, timeout=30) as r, open(tmp, "wb") as f:
            while True:
                b = r.read(65536)
                if not b:
                    break
                h.update(b)
                f.write(b)
        if entry.get("sha256") and h.hexdigest() != entry["sha256"]:
            raise ValueError("download is corrupt (checksum mismatch)")
        return install_package(tmp)
    finally:
        os.remove(tmp)


def make_package(folder, out_path):
    """Zip an app folder into a .mosapp (used by build/make_mosapp.sh and tests)."""
    m = _read_manifest(folder)
    validate_manifest(m, set(os.listdir(folder)))
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for fn in files:
                if fn.endswith(".pyc"):
                    continue
                full = os.path.join(root, fn)
                z.write(full, os.path.relpath(full, folder))
    return out_path
