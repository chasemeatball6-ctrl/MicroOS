# Hardware compatibility guide

MicroOS has exactly **one** hardware target: the **Raspberry Pi Zero 2 W** (BCM2710A1, 4× Cortex-A53,
512 MB RAM) running a 32-bit (armhf) system. Other Pi models may happen to boot the image but are
not supported or tested.

Status legend: ✅ supported by design and exercised in emulation · ⚠️ supported with limits ·
❌ not supported. **No item in this table has been verified on physical hardware by the MicroOS
build process** — see [testing.md](testing.md).

## Core board

| Item | Status | Notes |
|---|---|---|
| Pi Zero 2 W | ✅ | 32-bit kernel `kernel7.img`, device tree `bcm2710-rpi-zero-2-w.dtb` |
| Power supply | ⚠️ | Use 5 V / 2.5 A. Webcams and USB hubs draw extra current; under-voltage is reported in System Monitor |
| microSD | ✅ | 8 GB minimum, 16–32 GB A1 recommended |
| Wi-Fi 2.4 GHz | ✅ | NetworkManager. 5 GHz is not supported by the Zero 2 W |
| Bluetooth | ⚠️ | BlueZ: keyboards, mice, gamepads, speakers that pair without a PIN; PIN devices via Terminal (`bluetoothctl`) |
| Audio | ⚠️ | No headphone jack on the Zero 2 W: HDMI audio, USB audio adapters or I2S DACs |
| RTC | ❌ | No clock battery: time comes from NTP over Wi-Fi; alarms only ring while MicroOS is running |
| Rotation sensor | ❌ | None on the board — rotation is manual (by design, see rotation.md) |

## Displays

MicroOS draws to the Linux framebuffer provided by the display driver, so any panel with a working
Linux driver works; the layout adapts to the reported resolution.

| Display | Status | How |
|---|---|---|
| HDMI monitors / TVs (via mini-HDMI) | ✅ | automatic; force a mode with `video=HDMI-A-1:1024x600M@60` in cmdline.txt |
| Small HDMI panels 480×320, 800×480, 1024×600 (incl. USB touch) | ✅ | usually automatic; force the mode if the panel reports a wrong one |
| Official 7" DSI and DSI panels | ⚠️ | Zero 2 W has no DSI connector on most boards — only CSI. Not applicable |
| 3.5" SPI panels (ILI9486/ILI9341 + XPT2046 touch, "Waveshare 3.5 A", "MHS-3.5", "PiScreen") | ⚠️ | uncomment the matching `dtoverlay=` line in config.txt (MicroOS section). SPI refresh is slow (~10–20 fps full screen) — MicroOS redraws only on change |
| 2.8"/2.4" SPI 320×240 panels | ⚠️ | as above with the panel's overlay |
| E-paper | ❌ | no framebuffer refresh model suitable for an interactive UI |

Supported resolutions (layouts verified in simulation): 320×240, 480×320, 320×480, 480×800,
800×480, 800×600, 1024×600, 1280×720 and others. Very large modes (1920×1080) work but cost more CPU
per frame; prefer `video=HDMI-A-1:1280x720M@60` on the Zero 2 W.

## Input

| Device | Status | Notes |
|---|---|---|
| Resistive SPI touch (XPT2046 / ADS7846) | ✅ | single touch; calibrate in Settings → Touchscreen |
| USB capacitive / HID multitouch panels | ✅ | multitouch → pinch zoom in Gallery |
| USB mouse (wired or 2.4 GHz dongle) | ✅ | software pointer drawn by MicroOS, always aligned with rotation |
| USB keyboard | ✅ | US layout; full focus navigation; shortcuts in mouse.md |
| USB gamepad (XInput / generic HID) | ⚠️ | D-pad/A/B/Start mapped to navigation; no game API |
| Bluetooth keyboard / mouse | ⚠️ | after pairing in the Bluetooth app |

Touch and mouse can be used at the same time. USB requires a micro-USB OTG adapter or hub on the
port marked **USB**; a powered hub is recommended when a webcam is attached.

## Camera

| Camera | Status | Notes |
|---|---|---|
| USB UVC webcams (MJPEG and/or YUYV) | ✅ | V4L2 via ffmpeg; hot-plug and reconnect |
| Raspberry Pi CSI camera modules | ❌ in MOS 1.0 | need libcamera; planned |

## Power button and power switching

Software alone **cannot switch on a Pi that has no power**. Two supported arrangements:

### Option A — physical power switch (simplest)
An inline switch on the USB power cable. Always **shut down from MicroOS first** (power menu →
Shut down), wait until the screen goes dark and the green LED stops flashing, *then* switch off.
Turning it on boots MicroOS.

### Option B — GPIO momentary button (safe shutdown + wake)
Wire a normally-open push button between **GPIO3 (physical pin 5)** and **GND (pin 6)**. Enable it in
**Settings → Power → GPIO power button** (or uncomment the `gpio-shutdown` line in config.txt) and
restart.
* short press → MicroOS power menu (or screen on/off, configurable)
* hold 3 seconds → safe shutdown
* press while the Pi is halted (still powered) → the Pi boots again
* GPIO3 is also I2C SCL: do not use this with I2C devices on GPIO2/3.

### Option B+ — power-latching circuit
With a latching power controller (e.g. a Pololu-style pushbutton power switch or a UPS HAT with a
"power off" input), add `dtoverlay=gpio-poweroff,gpiopin=26,active_low=1` (pin of your choice) so the
Pi signals the circuit to cut power after shutdown. The button then really powers the board on and
off. Battery percentage appears in the status bar only if the board has a Linux `power_supply`
driver; I2C-only fuel gauges are not supported in MOS 1.0.

## Memory budget (measured in simulation, x86-64 — real ARM numbers will differ)

See [testing.md](testing.md) for measurements. The image enables zram swap (rpi-swap),
`gpu_mem=64`, and MicroOS closes background apps when available memory drops below 60 MB.
