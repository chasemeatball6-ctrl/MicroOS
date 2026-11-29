# Cameras: USB webcams and ribbon (CSI) cameras

MicroOS works with two kinds of camera, in the same Camera and QR Scanner apps:

* **Raspberry Pi ribbon cameras** on the Pi's camera connector (see below), and
* **USB webcams**.

## Ribbon (CSI) camera

Supported: the official Raspberry Pi camera modules (Camera Module 1/2/3, NoIR and Wide versions,
HQ Camera, Global Shutter) and other cameras that work with Raspberry Pi OS's `rpicam` / libcamera.

1. **Turn the Pi off** and unplug it. Never connect a camera while it is powered.
2. Use a **Pi Zero camera cable**: the Zero 2 W has the *small 22-pin* connector, so the standard
   cable that comes with most camera modules does not fit. Zero cables are 22-pin on one end
   and 15-pin on the other.
3. Gently pull the connector's dark latch out ~1 mm, slide the cable in with the **contacts facing the
   board**, push the latch back. Do the same at the camera end.
4. Power on. The camera is found automatically (`camera_auto_detect=1` in `config.txt`).
5. Open **Camera**. The ribbon camera is listed first (for example *Camera Module 3 - ribbon (imx708)*).
   With a USB webcam connected too, switch with the ⟲ button or in ⚙ → Camera.

How it works: `rpicam-vid` streams raw YUV frames (no encoding) into the same ffmpeg pipeline used
for webcams; photos are taken by `rpicam-still` at the **full sensor resolution** (e.g. 12 MP on
Camera Module 3); videos are MJPEG in `.mkv`. Mirror and 180° rotation are done by the camera,
90°/270° photos are rotated afterwards.

If the app says *No ribbon camera found*: check the cable direction and that it is fully in both
latches, and that it is a Zero cable.

Status: tested with stand-in `rpicam` tools (detection, live preview, photos, recording,
stopping); **not yet tested with a real ribbon camera on a Pi.**

## USB webcam

MicroOS supports **USB Video Class (UVC) webcams** — almost every USB webcam — through the Linux
V4L2 interface. Capture and decoding are done by `ffmpeg` in a separate process, which scales frames
to the preview size in efficient C code before handing them to MicroOS.

## Connecting

1. Plug the webcam into a micro-USB OTG adapter or hub on the Pi's **USB** port (not PWR IN).
   A powered hub is recommended — webcams can draw 200–500 mA.
2. MicroOS shows a *Camera connected* notification within ~3 seconds. No restart needed.
3. Open **Camera** (or the camera widget / dock icon).

## Using the Camera app

| Control | Action |
|---|---|
| Shutter (white circle) / Space | take a photo (full selected resolution) |
| PHOTO / VIDEO, or swipe left/right on the preview | switch mode |
| Red button in video mode | start / stop recording |
| ⏱ | self-timer: off → 3 s → 10 s |
| ⚙ | resolution, camera choice, mirror, preview rotation, device info |
| ⟲ (when more than one camera) | switch camera |
| Thumbnail | opens the last photo in Gallery |

Layouts: controls on the **right** in landscape, at the **bottom** in portrait; the preview is
fitted to the screen at every resolution.

Files: photos `Pictures/Camera/IMG_YYYYMMDD_HHMMSS.jpg`, videos `Pictures/Camera/VID_….mkv`
(MJPEG stream copied without re-encoding — light on the Zero 2 W) or `.avi` for YUYV-only cameras.

## Resources and privacy

* The camera process only runs while Camera or QR Scanner is in the foreground. Leaving the app,
  locking the screen or the screen timing out stops it and releases the device.
* A green dot in the status bar shows when a camera is in use.
* Settings → Privacy → *Camera access* turns camera use off for all apps.

## Reconnection

If the webcam is unplugged, the preview shows *Camera disconnected — waiting for a USB webcam* and
restarts automatically when it is plugged back in. A recording in progress is stopped and the part
recorded so far is kept.

## Limits on the Pi Zero 2 W

* Preview is limited to ≈640 px on the long side on large screens to save CPU (≈15 fps).
* Photos use the camera's native resolution up to 1920×1080; very high resolutions take 1–3 s.
* Video records what the camera delivers; H.264 software encoding is not used (too slow).
* No audio recording in MOS 1.0.

## Troubleshooting

* *No camera connected*: check the OTG adapter (data-capable!), try another cable, check
  **Recovery → Camera** diagnostics (`v4l2-ctl --list-formats-ext` output).
* *Camera is in use by another program*: close the other app (only one app can open a webcam).
* Dark first frames: the still capture waits 0.4 s for auto-exposure; some cameras need longer.
