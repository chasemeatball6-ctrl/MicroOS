"""Client for the Tube engine worker (see worker.py).

The worker is started on first use and stopped when the Tube app closes.
yt-dlp is looked up in, in order:
  1. ~/.local/share/microos/tube/engine   (installed by "Update video engine")
  2. /usr/lib/microos/vendor/tube         (bundled in the image)
  3. MOS_TUBE_ENGINE                      (development)
"""
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import urllib.request
import zipfile

from ..core import paths, util, log

L = log.get("tube")
USER_ENGINE = os.path.join(paths.DATA_DIR, "tube", "engine")
SYSTEM_ENGINE = "/usr/lib/microos/vendor/tube"
PACKAGES = ("yt-dlp", "yt-dlp-ejs")


def engine_dirs():
    dirs = [USER_ENGINE, SYSTEM_ENGINE]
    if os.environ.get("MOS_TUBE_ENGINE"):
        dirs.append(os.environ["MOS_TUBE_ENGINE"])
    return [d for d in dirs if os.path.isdir(os.path.join(d, "yt_dlp"))]


class Request:
    def __init__(self, rid, op):
        self.id, self.op = rid, op
        self.done = False
        self.ok = False
        self.result = None
        self.error = None
        self.progress = 0.0
        self.cancelled = False


class Engine:
    def __init__(self):
        self.proc = None
        self.lock = threading.Lock()
        self.pending = {}
        self.next_id = 1
        self.ready = None          # None = starting, True / False
        self.start_error = None

    # -- process ---------------------------------------------------------
    def start(self):
        with self.lock:
            if self.proc and self.proc.poll() is None:
                return
            dirs = engine_dirs()
            if not dirs:
                self.ready, self.start_error = False, "engine-missing"
                return
            env = dict(os.environ, MOS_TUBE_PATH=os.pathsep.join(dirs),
                       MOS_TUBE_CACHE=os.path.join(paths.CACHE_DIR, "tube", "engine-cache"), PYTHONUNBUFFERED="1")
            root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            env["PYTHONPATH"] = root
            self.ready = None
            try:
                self.proc = subprocess.Popen([sys.executable, "-m", "microos.tube.worker"], stdin=subprocess.PIPE,
                                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1,
                                             env=env, cwd=root)
            except OSError as e:
                self.ready, self.start_error = False, str(e)
                return
            threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()

    def stop(self):
        with self.lock:
            p, self.proc = self.proc, None
        if p and p.poll() is None:
            try:
                p.stdin.close()
            except OSError:
                pass
            p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
        for r in list(self.pending.values()):
            r.done, r.error = True, "stopped"
        self.pending.clear()

    def _reader(self, proc):
        for line in proc.stdout:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            rid = msg.get("id")
            if rid == 0:
                res = msg.get("result") or {}
                self.ready = bool(res.get("ready"))
                self.start_error = None if self.ready else "engine-missing"
                if not self.ready:
                    L.warning("tube engine unavailable: %s", res.get("error"))
                util.wake()
                continue
            r = self.pending.get(rid)
            if not r:
                continue
            if "progress" in msg:
                r.progress = msg["progress"]
            else:
                r.ok = bool(msg.get("ok"))
                r.result = msg.get("result")
                r.error = msg.get("error")
                r.done = True
                self.pending.pop(rid, None)
            util.wake()
        # worker died
        for r in list(self.pending.values()):
            r.done, r.error = True, "The video engine stopped unexpectedly."
        self.pending.clear()
        if self.ready is None:
            self.ready, self.start_error = False, "engine-crashed"
        util.wake()

    # -- requests ----------------------------------------------------------
    def call(self, op, **args):
        self.start()
        with self.lock:
            rid = self.next_id
            self.next_id += 1
        r = Request(rid, op)
        if not self.proc or self.proc.poll() is not None:
            r.done, r.error = True, self.start_error or "engine-missing"
            return r
        self.pending[rid] = r
        try:
            self.proc.stdin.write(json.dumps(dict(args, id=rid, op=op)) + "\n")
            self.proc.stdin.flush()
        except (OSError, ValueError) as e:
            self.pending.pop(rid, None)
            r.done, r.error = True, str(e)
        return r


ENGINE = Engine()


def update_engine(progress=None):
    """Download the newest yt-dlp + yt-dlp-ejs wheels from PyPI and unpack them into USER_ENGINE.

    Pure-Python wheels, so no pip is needed.  Returns the new version string."""
    tmp = USER_ENGINE + ".new"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    version = None
    for i, pkg in enumerate(PACKAGES):
        meta = json.load(urllib.request.urlopen("https://pypi.org/pypi/%s/json" % pkg, timeout=30))
        wheel = next(f for f in meta["urls"] if f["packagetype"] == "bdist_wheel" and f["filename"].endswith("-none-any.whl"))
        data = urllib.request.urlopen(wheel["url"], timeout=120).read()
        import hashlib
        if hashlib.sha256(data).hexdigest() != wheel["digests"]["sha256"]:
            raise ValueError("download of %s was corrupted" % pkg)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            z.extractall(tmp)
        if pkg == "yt-dlp":
            version = meta["info"]["version"]
        if progress:
            progress((i + 1) / float(len(PACKAGES)))
    if not os.path.isdir(os.path.join(tmp, "yt_dlp")):
        raise ValueError("unexpected package layout")
    old = USER_ENGINE + ".old"
    shutil.rmtree(old, ignore_errors=True)
    if os.path.isdir(USER_ENGINE):
        os.replace(USER_ENGINE, old)
    os.replace(tmp, USER_ENGINE)
    shutil.rmtree(old, ignore_errors=True)
    ENGINE.stop()
    return version
