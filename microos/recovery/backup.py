"""Backup and restore of MicroOS settings and user data (Part 17 / Part 19).

A backup is a .tar.gz with a small manifest.  "Settings" backups contain
~/.config/microos and the SQLite database (notes, contacts, events,
alarms ...); "full" backups also include Documents, Pictures, Music and
Videos.
"""
import json
import os
import shutil
import sqlite3
import tarfile
import tempfile
import time

from .. import VERSION
from ..core import paths

MEDIA = ["Documents", "Pictures", "Music", "Videos"]


def backup_dir():
    d = paths.USER_DIRS["Backups"]
    os.makedirs(d, exist_ok=True)
    return d


def create(full=False, dest_dir=None, progress=None):
    dest_dir = dest_dir or backup_dir()
    name = time.strftime("MicroOS-backup-%Y%m%d-%H%M%S") + ("-full" if full else "") + ".tar.gz"
    dest = os.path.join(dest_dir, name)
    work = tempfile.mkdtemp(prefix="mosbak-")
    try:
        # consistent copy of the live database
        db_src = os.path.join(paths.DATA_DIR, "mos.db")
        if os.path.exists(db_src):
            src = sqlite3.connect(db_src)
            dst = sqlite3.connect(os.path.join(work, "mos.db"))
            src.backup(dst)
            dst.close()
            src.close()
        man = {"product": "MicroOS", "version": VERSION, "created": time.time(), "full": full}
        with open(os.path.join(work, "backup.json"), "w") as f:
            json.dump(man, f)
        with tarfile.open(dest + ".part", "w:gz") as tf:
            tf.add(os.path.join(work, "backup.json"), "backup.json")
            if os.path.exists(os.path.join(work, "mos.db")):
                tf.add(os.path.join(work, "mos.db"), "data/mos.db")
            if os.path.isdir(paths.CONFIG_DIR):
                tf.add(paths.CONFIG_DIR, "config")
            if full:
                for i, m in enumerate(MEDIA):
                    d = paths.USER_DIRS[m]
                    if os.path.isdir(d):
                        tf.add(d, "home/" + m)
                    if progress:
                        progress[0] = (i + 1) / float(len(MEDIA))
        os.replace(dest + ".part", dest)
        return dest
    finally:
        shutil.rmtree(work, ignore_errors=True)


def list_backups():
    out = []
    dirs = [backup_dir()]
    if os.path.isdir(paths.MEDIA_DIR):
        dirs += [os.path.join(paths.MEDIA_DIR, d) for d in os.listdir(paths.MEDIA_DIR)]
    for d in dirs:
        try:
            for fn in os.listdir(d):
                if fn.startswith("MicroOS-backup-") and fn.endswith(".tar.gz"):
                    p = os.path.join(d, fn)
                    out.append((p, os.path.getmtime(p), os.path.getsize(p)))
        except OSError:
            pass
    return sorted(out, key=lambda x: -x[1])


def restore(path):
    """Restore settings + database (and media for full backups). The interface must restart afterwards."""
    with tarfile.open(path, "r:gz") as tf:
        members = []
        for m in tf.getmembers():
            if m.name.startswith("/") or ".." in m.name.split("/") or m.issym() or m.islnk() or m.isdev():
                raise ValueError("unsafe entry in backup: %s" % m.name)
            members.append(m)
        names = {m.name for m in members}
        if "backup.json" not in names:
            raise ValueError("not a MicroOS backup")
        work = tempfile.mkdtemp(prefix="mosrestore-")
        try:
            tf.extractall(work, members=members, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
            from ..database import db
            db.close()
            if os.path.isdir(os.path.join(work, "config")):
                if os.path.isdir(paths.CONFIG_DIR):
                    shutil.rmtree(paths.CONFIG_DIR + ".old", ignore_errors=True)
                    os.rename(paths.CONFIG_DIR, paths.CONFIG_DIR + ".old")
                shutil.copytree(os.path.join(work, "config"), paths.CONFIG_DIR)
            if os.path.exists(os.path.join(work, "data", "mos.db")):
                os.makedirs(paths.DATA_DIR, exist_ok=True)
                for ext in ("", "-wal", "-shm"):
                    try:
                        os.remove(os.path.join(paths.DATA_DIR, "mos.db" + ext))
                    except OSError:
                        pass
                shutil.copy2(os.path.join(work, "data", "mos.db"), os.path.join(paths.DATA_DIR, "mos.db"))
            home = os.path.join(work, "home")
            if os.path.isdir(home):
                for m in os.listdir(home):
                    if m in MEDIA:
                        shutil.copytree(os.path.join(home, m), paths.USER_DIRS[m], dirs_exist_ok=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)


def prune(keep):
    items = [b for b in list_backups() if os.path.dirname(b[0]) == backup_dir()]
    for p, _, _ in items[keep:]:
        try:
            os.remove(p)
        except OSError:
            pass


def auto_backup_due(settings):
    return settings["backup.auto"] and time.time() - (settings["backup.last"] or 0) > 7 * 86400
