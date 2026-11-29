"""Ribbon (CSI) camera support in the Camera app, with stand-in rpicam tools.

The stand-ins behave like the real ones as far as MicroOS is concerned:
  rpicam-hello --list-cameras  prints the real listing format (Camera Module 3)
  rpicam-vid ... --codec yuv420 -o -   streams raw YUV420 frames until SIGINT
  rpicam-vid ... --codec mjpeg -o -    streams MJPEG until SIGINT
  rpicam-still ... -o file.jpg         writes a JPEG at the requested size
so this checks MicroOS's pipeline end to end (detection, live preview, photo,
recording), but NOT the real libcamera/camera hardware.
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

results = []
LISTING = """Available cameras
-----------------
0 : imx708 [4608x2592 10-bit RGGB] (/base/soc/i2c0mux/i2c@1/imx708@1a)
    Modes: 'SRGGB10_CSI2P' : 1536x864 [120.13 fps - (768, 432)/3072x1728 crop]
                             2304x1296 [56.03 fps - (0, 0)/4608x2592 crop]
                             4608x2592 [14.35 fps - (0, 0)/4608x2592 crop]
"""

VID = r'''#!/usr/bin/env python3
import signal, subprocess, sys
a = sys.argv[1:]
def opt(k, d=None):
    return a[a.index(k) + 1] if k in a else d
w, h, fps = int(opt("--width", 640)), int(opt("--height", 480)), int(opt("--framerate", 15))
codec = opt("--codec", "h264")
fmt = ["-f", "rawvideo", "-pix_fmt", "yuv420p"] if codec == "yuv420" else ["-f", "mjpeg", "-q:v", "5"]
p = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-re", "-f", "lavfi", "-i",
                      "testsrc2=size=%dx%d:rate=%d" % (w, h, fps)] + fmt + ["-"], stdout=sys.stdout.buffer)
signal.signal(signal.SIGINT, lambda *x: (p.terminate(), sys.exit(0)))
signal.signal(signal.SIGTERM, lambda *x: (p.terminate(), sys.exit(0)))
p.wait()
'''

STILL = r'''#!/usr/bin/env python3
import subprocess, sys
a = sys.argv[1:]
def opt(k, d=None):
    return a[a.index(k) + 1] if k in a else d
w, h = int(opt("--width", 640)), int(opt("--height", 480))
open(sys.argv[0] + ".args", "w").write(" ".join(a))
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=%dx%d" % (w, h),
                "-frames:v", "1", opt("-o")], check=True)
'''


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (("   [%s]" % (detail,)) if detail != "" and not cond else ""))


def tools_dir():
    d = tempfile.mkdtemp(prefix="rpicam")
    def put(name, body):
        p = os.path.join(d, name)
        open(p, "w").write(body)
        os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
    put("rpicam-hello", "#!/bin/sh\ncat <<'EOF'\n" + LISTING + "EOF\n")
    put("rpicam-vid", VID)
    put("rpicam-still", STILL)
    return d


def main():
    if not shutil.which("ffmpeg"):
        print("SKIP: ffmpeg missing")
        return 0
    d = tools_dir()
    os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]
    from microos.camera import capture
    from microos.hardware import info
    info.cameras = lambda: []          # no USB webcams in this test

    # listing parser on the real format
    cams = capture.parse_csi_list(LISTING)
    check("listing parsed: one ribbon camera, full sensor size", cams == [("csi:0", "Camera Module 3 - ribbon (imx708)", (4608, 2592))], cams)
    check("Camera app sees the ribbon camera", [c[0] for c in capture.list_cameras()] == ["csi:0"])
    fm = capture.formats("csi:0")
    check("preview sizes offered (multiples of 64 wide)", fm["CSI"] == [(640, 480), (1280, 720), (1920, 1080)], fm)
    check("photos use the full sensor resolution", fm["CSI_STILL"] == [(4608, 2592)])

    # live preview through the real Stream class
    st = capture.Stream("csi:0", (640, 480), (320, 240), fm)
    t0 = time.time()
    while st.frame_no < 10 and time.time() - t0 < 15 and st.running:
        time.sleep(0.05)
    check("live preview frames arrive (%d frames)" % st.frame_no, st.frame_no >= 10, st.error)
    check("preview frame has the right size", st.frame is not None and len(st.frame) == 320 * 240 * 3)
    st.stop()
    time.sleep(0.3)
    check("camera released after stop", st.src.poll() is not None and st.proc.poll() is not None,
          (st.src.poll(), st.proc.poll()))

    # photo
    out = tempfile.mkdtemp()
    ok, msg = capture.capture_photo("csi:0", (640, 480), fm, os.path.join(out, "p.jpg"), rotation=0, mirror=True)
    import pygame
    check("photo taken", ok, msg)
    if ok:
        check("photo is full sensor size", pygame.image.load(msg).get_size() == (4608, 2592))
        args = open(os.path.join(d, "rpicam-still.args")).read()
        check("mirror passed to the camera", "--hflip" in args, args)
    ok, msg = capture.capture_photo("csi:0", (640, 480), fm, os.path.join(out, "r.jpg"), rotation=90)
    check("90 degree photo is rotated", ok and pygame.image.load(msg).get_size() == (2592, 4608), msg)

    # recording
    rec = os.path.join(out, "v.mkv")
    st = capture.Stream("csi:0", (640, 480), (320, 240), fm, record_path=rec)
    t0 = time.time()
    while st.frame_no < 30 and time.time() - t0 < 20 and st.running:
        time.sleep(0.05)
    check("preview runs while recording", st.frame_no >= 30, st.error)
    st.stop()
    rc = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height:format=duration",
                         "-of", "default=nw=1", rec], capture_output=True, text=True)
    check("recording saved and readable (%s)" % " ".join(rc.stdout.split()), rc.returncode == 0 and "mjpeg" in rc.stdout
          and "width=640" in rc.stdout, rc.stderr[-200:])

    # no camera connected
    open(os.path.join(d, "rpicam-hello"), "w").write("#!/bin/sh\necho 'No cameras available!'\n")
    capture._csi_cache["t"] = 0
    check("no ribbon camera -> empty list", capture.list_cameras() == [])

    failed = [n for n, ok in results if not ok]
    print("%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    shutil.rmtree(d, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
