"""USB webcam capture through V4L2 using ffmpeg (Part 11).

ffmpeg talks V4L2 directly, decodes MJPEG/YUYV in efficient C code and
hands scaled RGB frames to MicroOS through a pipe, so Python never touches
full-resolution pixels.  The camera process only runs while the Camera or
QR Scanner app is in the foreground and is killed on pause/close.

For automated tests set MOS_CAMERA_TEST=1: a synthetic ffmpeg test pattern
replaces the device so the same pipeline can be exercised without hardware.
"""
import os
import re
import signal
import subprocess
import threading
import time

from ..core import util, log
from ..hardware import info

L = log.get("camera")
TEST = os.environ.get("MOS_CAMERA_TEST") == "1"


def list_cameras():
    if TEST:
        return [("test", "Test pattern camera")]
    return info.cameras()


def formats(dev):
    """{'MJPG': [(w,h),...], 'YUYV': [...]} via v4l2-ctl."""
    if TEST or dev == "test":
        return {"MJPG": [(320, 240), (640, 480), (1280, 720)]}
    rc, out, _ = util.run(["v4l2-ctl", "-d", dev, "--list-formats-ext"], timeout=5)
    res = {}
    cur = None
    for ln in out.splitlines():
        m = re.search(r"\[\d+\]: '(\w+)'", ln)
        if m:
            cur = m.group(1)
            res.setdefault(cur, [])
            continue
        m = re.search(r"Size: Discrete (\d+)x(\d+)", ln)
        if m and cur:
            sz = (int(m.group(1)), int(m.group(2)))
            if sz not in res[cur]:
                res[cur].append(sz)
    return res


def input_args(dev, size, fmts, fps=15):
    if TEST or dev == "test":
        return ["-re", "-f", "lavfi", "-i", "testsrc2=size=%dx%d:rate=%d" % (size[0], size[1], fps)]
    args = ["-f", "v4l2", "-thread_queue_size", "64"]
    if "MJPG" in fmts and (not fmts.get("MJPG") or tuple(size) in fmts["MJPG"]):
        args += ["-input_format", "mjpeg"]
    args += ["-video_size", "%dx%d" % tuple(size), "-framerate", str(fps), "-i", dev]
    return args


def best_size(fmts, wanted):
    sizes = fmts.get("MJPG") or fmts.get("YUYV") or next(iter(fmts.values()), [])
    if not sizes:
        return tuple(wanted)
    if tuple(wanted) in sizes:
        return tuple(wanted)
    return min(sizes, key=lambda s: abs(s[0] * s[1] - wanted[0] * wanted[1]))


def _even(v):
    return max(2, int(v) // 2 * 2)


class Stream:
    """A running ffmpeg process producing RGB preview frames (and optionally recording)."""

    def __init__(self, dev, cap_size, out_size, fmts, record_path=None, fps=15):
        self.dev = dev
        self.out_w, self.out_h = _even(out_size[0]), _even(out_size[1])
        self.frame = None
        self.frame_no = 0
        self.error = None
        self.running = True
        self.record_path = record_path
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"] + input_args(dev, cap_size, fmts, fps)
        if record_path:
            mj = "MJPG" in fmts and not TEST
            if mj and record_path.endswith(".mkv"):
                cmd += ["-map", "0:v", "-c:v", "copy", record_path]          # no re-encode: cheap on the Zero 2 W
            else:
                cmd += ["-map", "0:v", "-c:v", "mjpeg", "-q:v", "6", record_path]
        cmd += ["-map", "0:v", "-vf", "scale=%d:%d" % (self.out_w, self.out_h), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        if record_path:
            cmd[cmd.index("-nostdin")] = "-y"   # recording needs stdin to stop gracefully with 'q'
        L.info("camera: %s", " ".join(cmd))
        try:
            self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                         stdin=subprocess.PIPE if record_path else subprocess.DEVNULL, bufsize=0)
        except FileNotFoundError:
            self.proc = None
            self.error = "ffmpeg is not installed"
            self.running = False
            return
        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()

    def _reader(self):
        n = self.out_w * self.out_h * 3
        f = self.proc.stdout
        while self.running:
            buf = bytearray()
            while len(buf) < n:
                chunk = f.read(n - len(buf))
                if not chunk:
                    break
                buf += chunk
            if len(buf) < n:
                break
            self.frame = bytes(buf)
            self.frame_no += 1
            util.wake()
        rc = self.proc.poll()
        if self.running:
            err = b""
            try:
                err = self.proc.stderr.read() or b""
            except (OSError, ValueError):
                pass
            msg = err.decode("utf8", "replace").strip().splitlines()
            self.error = (msg[-1] if msg else "camera stopped") if rc not in (0, None) or not self.frame else "camera stopped"
            if "busy" in self.error.lower():
                self.error = "The camera is in use by another program"
            elif "No such file" in self.error:
                self.error = "Camera disconnected"
            L.warning("camera stream ended: %s", self.error)
        self.running = False
        util.wake()

    def stop(self):
        self.running = False
        p = self.proc
        if not p:
            return
        try:
            if self.record_path and p.poll() is None:
                p.stdin.write(b"q")
                p.stdin.flush()
                p.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired, ValueError):
            pass
        if p.poll() is None:
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill()
        for s in (p.stdout, p.stderr, p.stdin):
            try:
                s and s.close()
            except OSError:
                pass


def capture_photo(dev, size, fmts, path, rotation=0, mirror=False):
    """Grab one full-resolution JPEG. Returns (ok, message)."""
    vf = []
    if mirror:
        vf.append("hflip")
    vf += {90: ["transpose=1"], 180: ["hflip", "vflip"], 270: ["transpose=2"]}.get(rotation, [])
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + input_args(dev, size, fmts, 15)
    if not TEST:
        cmd += ["-ss", "0.4"]       # let auto-exposure settle
    cmd += ["-frames:v", "1"] + (["-vf", ",".join(vf)] if vf else []) + ["-q:v", "3", path]
    rc, out, err = util.run(cmd, timeout=20)
    if rc == 0 and os.path.exists(path):
        return True, path
    return False, (err.strip().splitlines() or ["capture failed"])[-1]
