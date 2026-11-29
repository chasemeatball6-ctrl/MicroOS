"""Camera capture (Part 11): USB webcams through V4L2, and Raspberry Pi ribbon
(CSI) cameras through libcamera's rpicam-vid / rpicam-still.

Ribbon cameras get ids "csi:0", "csi:1"...  rpicam-vid streams raw YUV420 frames
(no encoding) into the same ffmpeg pipeline that scales them to RGB for the
preview, so the Camera and QR Scanner apps work the same with either kind.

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


CSI_SIZES = [(640, 480), (1280, 720), (1920, 1080)]    # widths are multiples of 64: no row padding


def rpicam(tool):
    """rpicam-* (Raspberry Pi OS 12+) or the older libcamera-* name, if installed."""
    import shutil
    return shutil.which("rpicam-" + tool) or shutil.which("libcamera-" + tool)


_csi_cache = {"t": 0, "list": []}


def csi_cameras():
    """[(id, name, (sensor_w, sensor_h))] of ribbon cameras found by libcamera (cached 10 s)."""
    if time.monotonic() - _csi_cache["t"] < 10:
        return _csi_cache["list"]
    res = []
    tool = rpicam("hello")
    if tool:
        rc, out, err = util.run([tool, "--list-cameras"], timeout=15)
        res = parse_csi_list(out + "\n" + err)
    _csi_cache.update(t=time.monotonic(), list=res)
    return res


def parse_csi_list(text):
    res = []
    for m in re.finditer(r"^\s*(\d+)\s*:\s*(\S+)\s*\[(\d+)x(\d+)", text, re.M):
        sensor = m.group(2)
        nice = {"ov5647": "Camera Module 1", "imx219": "Camera Module 2", "imx708": "Camera Module 3",
                "imx477": "HQ Camera", "imx296": "Global Shutter Camera", "imx500": "AI Camera"}.get(sensor.split("_")[0], "")
        name = "Ribbon camera %s (%s)" % (m.group(1), sensor) if not nice else "%s - ribbon (%s)" % (nice, sensor)
        res.append(("csi:" + m.group(1), name, (int(m.group(3)), int(m.group(4)))))
    return res


def is_csi(dev):
    return bool(dev) and str(dev).startswith("csi:")


def list_cameras():
    if TEST:
        return [("test", "Test pattern camera")]
    return [(d, n) for d, n, _ in csi_cameras()] + info.cameras()


def formats(dev):
    """{'MJPG': [(w,h),...], 'YUYV': [...]} via v4l2-ctl."""
    if TEST or dev == "test":
        return {"MJPG": [(320, 240), (640, 480), (1280, 720)]}
    if is_csi(dev):
        sensor = next((sz for d, _, sz in csi_cameras() if d == dev), (1920, 1080))
        sizes = [sz for sz in CSI_SIZES if sz[0] <= sensor[0] and sz[1] <= sensor[1]] or [CSI_SIZES[0]]
        return {"CSI": sizes, "CSI_STILL": [sensor]}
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
    sizes = fmts.get("CSI") or fmts.get("MJPG") or fmts.get("YUYV") or next(iter(fmts.values()), [])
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
        self.src = None
        if is_csi(dev):
            # rpicam-vid -> raw YUV420 (or MJPEG when recording) on stdout -> ffmpeg
            w, h = cap_size
            src = [rpicam("vid") or "rpicam-vid", "-n", "-t", "0", "--camera", dev.split(":")[1],
                   "--width", str(w), "--height", str(h), "--framerate", str(fps), "-o", "-"]
            if record_path:
                src += ["--codec", "mjpeg", "--quality", "85"]
                inp = ["-f", "mjpeg", "-i", "pipe:0"]
            else:
                src += ["--codec", "yuv420"]
                inp = ["-f", "rawvideo", "-pix_fmt", "yuv420p", "-video_size", "%dx%d" % (w, h), "-framerate", str(fps),
                       "-i", "pipe:0"]
            try:
                self.src = subprocess.Popen(src, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
            except (FileNotFoundError, TypeError):
                self.proc = None
                self.error = "The Raspberry Pi camera software (rpicam-apps) is not installed"
                self.running = False
                return
            cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"] + inp
        else:
            cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"] + input_args(dev, cap_size, fmts, fps)
        if record_path:
            mj = ("MJPG" in fmts or is_csi(dev)) and not TEST
            if mj and record_path.endswith(".mkv"):
                cmd += ["-map", "0:v", "-c:v", "copy", record_path]          # no re-encode: cheap on the Zero 2 W
            else:
                cmd += ["-map", "0:v", "-c:v", "mjpeg", "-q:v", "6", record_path]
        cmd += ["-map", "0:v", "-vf", "scale=%d:%d" % (self.out_w, self.out_h), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        if record_path and not self.src:
            cmd[cmd.index("-nostdin")] = "-y"   # recording needs stdin to stop gracefully with 'q'
        elif record_path:
            cmd.insert(cmd.index("-nostdin") + 1, "-y")
        L.info("camera: %s", " ".join(cmd))
        try:
            stdin = self.src.stdout if self.src else (subprocess.PIPE if record_path else subprocess.DEVNULL)
            self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=stdin, bufsize=0)
            if self.src:
                self.src.stdout.close()     # ffmpeg owns the pipe now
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
            if self.src:
                src_err = self._src_error()
                if src_err:
                    msg = [src_err]
            self.error = (msg[-1] if msg else "camera stopped") if rc not in (0, None) or not self.frame or self.src else "camera stopped"
            if "busy" in self.error.lower():
                self.error = "The camera is in use by another program"
            elif "No such file" in self.error:
                self.error = "Camera disconnected"
            L.warning("camera stream ended: %s", self.error)
        self.running = False
        util.wake()

    def _src_error(self):
        """A readable reason from rpicam-vid's output, if it failed."""
        try:
            if self.src.poll() is None:
                return None
            text = (self.src.stderr.read() or b"").decode("utf8", "replace")
        except (OSError, ValueError):
            return None
        low = text.lower()
        if "no cameras available" in low:
            return "No ribbon camera found - check the cable and that the camera is enabled"
        if "busy" in low or "in use" in low:
            return "The camera is in use by another program"
        lines = [ln.strip() for ln in text.splitlines() if "ERROR" in ln or "error" in ln]
        return lines[-1][:160] if lines else None

    def stop(self):
        self.running = False
        if self.src and self.src.poll() is None:
            # stop the camera first: ffmpeg then sees the end of the stream and closes files cleanly
            self.src.send_signal(signal.SIGINT)
            try:
                self.src.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.src.kill()
            if self.proc:
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
        p = self.proc
        if not p:
            return
        try:
            if self.record_path and not self.src and p.poll() is None and p.stdin:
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
    if is_csi(dev):
        return _csi_photo(dev, fmts, path, rotation, mirror)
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


def _csi_photo(dev, fmts, path, rotation, mirror):
    """Full sensor resolution still from a ribbon camera with rpicam-still."""
    tool = rpicam("still")
    if not tool:
        return False, "The Raspberry Pi camera software (rpicam-apps) is not installed"
    w, h = (fmts.get("CSI_STILL") or [(0, 0)])[0]
    cmd = [tool, "-n", "-t", "1000", "--camera", dev.split(":")[1], "-q", "92", "-o", path]
    if w and h:
        cmd += ["--width", str(w), "--height", str(h)]
    if mirror:
        cmd.append("--hflip")
    if rotation == 180:
        cmd += ["--rotation", "180"]
    rc, out, err = util.run(cmd, timeout=30)
    if rc != 0 or not os.path.exists(path):
        low = (err or "").lower()
        if "no cameras available" in low:
            return False, "No ribbon camera found - check the cable"
        return False, ((err or "").strip().splitlines() or ["capture failed"])[-1][:160]
    if rotation in (90, 270):
        # libcamera only flips; quarter turns are done afterwards
        tmp = path + ".rot.jpg"
        rc, _, err = util.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", path, "-vf",
                               "transpose=1" if rotation == 90 else "transpose=2", "-q:v", "3", tmp], timeout=30)
        if rc == 0 and os.path.exists(tmp):
            os.replace(tmp, path)
    return True, path
