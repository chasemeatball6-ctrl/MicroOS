"""MicroOS update packages (.mosupd) - format, verification, install, rollback.

A .mosupd file is a gzip'd tar containing

    manifest.json   {"product": "MicroOS", "version": "1.0.1", "min_version": "1.0.0",
                     "notes": "...", "files": {"<relative path>": "<sha256>", ...}}
    manifest.sig    Ed25519 signature of manifest.json (raw 64 bytes)
    payload/...     the new application layer (microos package, assets, wallpapers)

Only the MicroOS application layer is updated - never the bootloader,
kernel or firmware (Part 16).  Versions live side by side in
/usr/lib/microos/versions/<version> and /usr/lib/microos/current is a
symlink switched atomically, so a failed update is rolled back by pointing
the symlink at the previous version (done automatically by mos-session if
the new interface fails to start three times).

The privileged helper (root) re-runs the full verification before
installing; the UI-side check only gives early feedback.
"""
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import time

from .. import VERSION

SYSTEM_ROOT = os.environ.get("MOS_SYSTEM_ROOT", "/usr/lib/microos")
PUBKEY = os.path.join(SYSTEM_ROOT, "keys", "update-public.pem")
VERSIONS = os.path.join(SYSTEM_ROOT, "versions")
CURRENT = os.path.join(SYSTEM_ROOT, "current")
STATE = os.environ.get("MOS_STATE_DIR", "/var/lib/microos")
MAX_MEMBERS = 5000
MAX_TOTAL = 200 * 1024 * 1024


class UpdateError(Exception):
    pass


def vtuple(v):
    out = []
    for p in str(v).split("."):
        try:
            out.append(int(p))
        except ValueError:
            out.append(0)
    return tuple(out + [0] * (3 - len(out)))


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()


def verify_signature(manifest_path, sig_path, pubkey=PUBKEY):
    if not os.path.exists(pubkey):
        raise UpdateError("update signing key is missing on this device")
    p = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", pubkey, "-rawin",
                        "-in", manifest_path, "-sigfile", sig_path], capture_output=True, text=True, timeout=30)
    if p.returncode != 0 or "Success" not in (p.stdout + p.stderr):
        raise UpdateError("signature check failed - package is not from the MicroOS Team or was modified")


def _safe_members(tf):
    total = 0
    members = tf.getmembers()
    if len(members) > MAX_MEMBERS:
        raise UpdateError("package has too many files")
    for m in members:
        name = m.name
        if name.startswith("/") or ".." in name.split("/"):
            raise UpdateError("unsafe path in package: %s" % name)
        if m.issym() or m.islnk() or m.isdev() or m.isfifo():
            raise UpdateError("links and device files are not allowed in packages")
        total += m.size
        if total > MAX_TOTAL:
            raise UpdateError("package is too large")
    return members


def inspect(path, pubkey=PUBKEY, current=VERSION):
    """Verify a package completely in a temp dir. Returns (manifest, extracted_dir). Caller removes the dir."""
    work = tempfile.mkdtemp(prefix="mosupd-")
    try:
        with tarfile.open(path, "r:gz") as tf:
            members = _safe_members(tf)
            tf.extractall(work, members=members, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
        man_p = os.path.join(work, "manifest.json")
        sig_p = os.path.join(work, "manifest.sig")
        if not (os.path.exists(man_p) and os.path.exists(sig_p)):
            raise UpdateError("not a MicroOS update package")
        verify_signature(man_p, sig_p, pubkey)
        with open(man_p) as f:
            man = json.load(f)
        if man.get("product") != "MicroOS":
            raise UpdateError("package is for a different product")
        if vtuple(man.get("min_version", "0")) > vtuple(current):
            raise UpdateError("this update needs MicroOS %s or newer" % man["min_version"])
        payload = os.path.join(work, "payload")
        listed = man.get("files", {})
        found = set()
        for root, dirs, files in os.walk(payload):
            for fn in files:
                rel = os.path.relpath(os.path.join(root, fn), payload)
                found.add(rel)
                if rel not in listed:
                    raise UpdateError("unlisted file in package: %s" % rel)
                if sha256(os.path.join(root, fn)) != listed[rel]:
                    raise UpdateError("checksum mismatch: %s" % rel)
        missing = set(listed) - found
        if missing:
            raise UpdateError("package is incomplete (%d files missing)" % len(missing))
        if "microos/__init__.py" not in listed:
            raise UpdateError("package does not contain MicroOS")
        return man, work
    except UpdateError:
        shutil.rmtree(work, ignore_errors=True)
        raise
    except (tarfile.TarError, OSError, ValueError) as e:
        shutil.rmtree(work, ignore_errors=True)
        raise UpdateError("damaged package: %s" % e)


def installed_versions():
    try:
        return sorted(os.listdir(VERSIONS), key=vtuple)
    except OSError:
        return []


def current_version():
    try:
        return os.path.basename(os.readlink(CURRENT))
    except OSError:
        return VERSION


def switch_to(version):
    target = os.path.join(VERSIONS, version)
    if not os.path.isdir(target):
        raise UpdateError("version %s is not installed" % version)
    tmp = CURRENT + ".new"
    if os.path.lexists(tmp):
        os.remove(tmp)
    os.symlink(os.path.join("versions", version), tmp)
    os.replace(tmp, CURRENT)
    os.sync()


def history_path():
    return os.path.join(STATE, "update-history.json")


def record(event):
    hp = history_path()
    try:
        with open(hp) as f:
            hist = json.load(f)
    except (OSError, ValueError):
        hist = []
    event["ts"] = time.time()
    hist.insert(0, event)
    os.makedirs(os.path.dirname(hp), exist_ok=True)
    with open(hp + ".tmp", "w") as f:
        json.dump(hist[:50], f, indent=1)
    os.replace(hp + ".tmp", hp)


def history():
    try:
        with open(history_path()) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def install(path, pubkey=PUBKEY):
    """Root only. Verify, unpack beside the running version, switch atomically, keep the old one for rollback."""
    old = current_version()
    man, work = inspect(path, pubkey, old)
    ver = man["version"]
    try:
        if vtuple(ver) == vtuple(old):
            raise UpdateError("MicroOS %s is already installed" % ver)
        dest = os.path.join(VERSIONS, ver)
        staging = dest + ".staging"
        shutil.rmtree(staging, ignore_errors=True)
        shutil.copytree(os.path.join(work, "payload"), staging)
        # second verification of what actually landed on disk
        for rel, h in man["files"].items():
            if sha256(os.path.join(staging, rel)) != h:
                raise UpdateError("write verification failed for %s" % rel)
        if os.path.isdir(dest):
            shutil.rmtree(dest)
        os.rename(staging, dest)
        os.sync()
        with open(os.path.join(STATE, "update-pending.json"), "w") as f:
            json.dump({"from": old, "to": ver, "ts": time.time()}, f)
        switch_to(ver)
        record({"action": "install", "from": old, "to": ver, "result": "installed, waiting for first start"})
        # keep current + previous + factory version, drop the rest
        keep = {ver, old, "1.0.0"}
        for v in installed_versions():
            if v not in keep and not v.endswith(".staging"):
                shutil.rmtree(os.path.join(VERSIONS, v), ignore_errors=True)
        return ver
    finally:
        shutil.rmtree(work, ignore_errors=True)


def rollback():
    """Root only. Switch back to the previous installed version."""
    cur = current_version()
    vers = [v for v in installed_versions() if v != cur and not v.endswith(".staging")]
    if not vers:
        raise UpdateError("no previous version to roll back to")
    lower = [v for v in vers if vtuple(v) < vtuple(cur)]
    prev = max(lower, key=vtuple) if lower else max(vers, key=vtuple)
    switch_to(prev)
    try:
        os.remove(os.path.join(STATE, "update-pending.json"))
    except OSError:
        pass
    record({"action": "rollback", "from": cur, "to": prev, "result": "ok"})
    return prev


def build(src_root, out_path, version, private_key, notes="", min_version="1.0.0"):
    """Developer side: create a signed .mosupd from a source tree (used by build/make_update.sh)."""
    work = tempfile.mkdtemp(prefix="mosbuild-")
    try:
        payload = os.path.join(work, "payload")
        for part in ("microos", "assets", "wallpapers", "store_apps"):
            src = os.path.join(src_root, part)
            if os.path.isdir(src):
                shutil.copytree(src, os.path.join(payload, part),
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        # stamp the version into the payload
        init = os.path.join(payload, "microos", "__init__.py")
        with open(init) as f:
            txt = f.read()
        import re
        txt = re.sub(r'VERSION = "[^"]*"', 'VERSION = "%s"' % version, txt)
        txt = re.sub(r'VERSION_NAME = "[^"]*"', 'VERSION_NAME = "MOS %s"' % ".".join(version.split(".")[:2]), txt)
        with open(init, "w") as f:
            f.write(txt)
        files = {}
        for root, dirs, fns in os.walk(payload):
            for fn in fns:
                p = os.path.join(root, fn)
                files[os.path.relpath(p, payload)] = sha256(p)
        man = {"product": "MicroOS", "version": version, "min_version": min_version, "notes": notes,
               "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "files": files}
        mp = os.path.join(work, "manifest.json")
        with open(mp, "w") as f:
            json.dump(man, f, indent=1, sort_keys=True)
        subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", private_key, "-rawin", "-in", mp,
                        "-out", os.path.join(work, "manifest.sig")], check=True)
        with tarfile.open(out_path, "w:gz") as tf:
            for name in ("manifest.json", "manifest.sig", "payload"):
                tf.add(os.path.join(work, name), arcname=name)
        return out_path
    finally:
        shutil.rmtree(work, ignore_errors=True)
