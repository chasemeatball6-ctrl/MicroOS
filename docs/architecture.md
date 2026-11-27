# MicroOS architecture

```
 ┌──────────────────────────── SD card ────────────────────────────┐
 │ FAT boot partition: firmware, kernel7.img, dtbs, config.txt     │
 │   (+ MicroOS section), cmdline.txt (quiet, console on tty3),    │
 │   MICROOS-README.txt, microos-wifi.txt / microos-recovery flags  │
 ├──────────────────────────────────────────────────────────────────┤
 │ ext4 root: Raspberry Pi OS Lite armhf (Debian 13), no desktop   │
 │  systemd ─┬─ microos-splash (early, cats a pre-rendered frame)  │
 │           ├─ microos-bootcfg (Wi-Fi file, recovery/safe flags)  │
 │           ├─ NetworkManager, bluetooth, journald, zram swap      │
 │           ├─ microos.service  (user mos, tty1, Restart=always)   │
 │           │     └─ mos-session (failure counter → rollback →     │
 │           │          recovery → text recovery)                   │
 │           │            └─ python3 -m microos  (the interface)    │
 │           │                  └─ sudo mos-priv <action>  (root)   │
 │           └─ microos-shutdown-splash (at poweroff/reboot)        │
 │  /usr/lib/microos/versions/<ver>/microos  ← current (symlink)    │
 │  /var/lib/microos  (state: failures, update history, splash)     │
 │  /home/mos  (settings, database, user files)                     │
 └──────────────────────────────────────────────────────────────────┘
```

## Boot sequence

1. GPU firmware loads `kernel7.img` + Zero 2 W device tree (+ initramfs) — rainbow splash disabled.
2. Kernel boots quietly (console moved to tty3, logo and cursor hidden).
3. `microos-splash` paints the MicroOS boot frame as soon as `/dev/fb*` exists (from the 2nd boot on).
4. `microos-bootcfg` handles boot-partition files.
5. `microos.service` → `mos-session` → MicroOS: boot animation while detecting display, input,
   USB devices, cameras and starting services; then wizard (first boot) or lock screen.

## The interface process

| Package | Responsibility |
|---|---|
| `display/backend.py` | **FBBackend** (default: mmap `/dev/fbN`, 16/24/32 bpp, stride aware, FBIOBLANK, tty graphics mode, mode-change detection), SDL KMS/DRM, simulator window, headless |
| `display/metrics.py` | dp scale and layout classes from resolution |
| `rotation/transform.py` | logical↔physical maps, surface rotation, touch orientation fixes, affine calibration solver |
| `touch/evdev_source.py`, `core/input.py`, `mouse/pointer.py` | device classification and hot-plug, multitouch, pinch, relative/absolute mice, keyboards, gamepads, power key → logical events |
| `interface/ui.py` | immediate-mode toolkit: hit regions, gesture recognition, kinetic scrolling, focus navigation, animations, widgets |
| `interface/*` | text cache, vector icon set, on-screen keyboard, text area |
| `launcher/shell.py` | compositor, app lifecycle, global gestures/keys, timers, crash handling, main loop |
| `launcher/*` | home, widgets, wallpaper, lock, shade, recents, nav bar, power menu, dialogs, boot animation, wizard, system screens |
| `applications/*`, `settings/*` | the 30 apps, lazily imported on first launch |
| `notifications`, `power`, `hardware`, `storage`, `network`, `camera`, `updates`, `recovery`, `database` | services used by the shell and apps |

### Rendering model

The UI is *immediate mode*: on every frame the shell and the foreground app redraw from state and
ask "was this clicked?". Layout is therefore computed from the current screen size every frame,
which is what makes every screen adapt automatically to resolution, rotation, scaling and the
on-screen keyboard. Frames are only drawn when something happens (input, animation, timer, minute
change), the logical canvas is rotated once and copied into the framebuffer. Text renderings and
icons are cached; wallpapers are generated once per size.

### Memory strategy (512 MB)

* apps are imported only when launched; at most 4 kept in the background (1 in low-memory mode)
* camera/video decoding happens in ffmpeg processes that exist only while needed
* thumbnails cached on disk at display size; full images limited to ~2× screen size
* zram swap, `gpu_mem=64`, no desktop environment, unnecessary timers/services disabled

## Privilege separation

The interface runs as `mos` (groups video, input, render, audio, netdev, bluetooth …). Root actions
go through `/usr/lib/microos/bin/mos-priv`, the only command `mos` may run with sudo. It validates
every action and argument (hostnames, time zones, USB-only block devices, whitelisted services,
`.mosupd` paths, package names) and reads secrets from stdin.

## Failure handling

| Failure | Handling |
|---|---|
| exception in an app | app closed, crash stored, dialog offers restart; shell keeps running |
| interface process exits | systemd restarts it after 2 s, indefinitely |
| 3 failed starts after update | automatic rollback to previous version |
| 3 failed starts otherwise | graphical recovery mode |
| 6 failed starts | text-mode recovery menu (keyboard) |
| kernel / systemd hang | hardware watchdog reboot (15 s) |
| power loss | atomic writes, SQLite WAL, ext4 journal + fsck.repair |

## Build pipeline

`build/build_microos.sh` → unit tests → `create_image.sh` (download & verify pinned base image,
grow, overlay, ARM chroot `configure_microos.sh`, boot partition via mtools, shrink) →
`test_image.sh` (≈70 offline checks + the interface run inside the image under emulation) →
xz + SHA-256 + Raspberry Pi Imager JSON.

An equivalent pi-gen stage is provided in `build/pigen/` for people who prefer building with pi-gen
(not used for the shipped image; untested).
