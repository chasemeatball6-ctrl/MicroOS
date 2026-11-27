# MicroOS testing report

This document separates what was actually tested, and how, from what was only built or planned.
**Nothing has been tested on a physical Raspberry Pi Zero 2 W yet.** A simulated or emulated test
does not prove hardware compatibility.

## 1. Tested on actual hardware

| Test | Result |
|---|---|
| Any test on a Raspberry Pi Zero 2 W | **Not done** — no hardware was available to the build environment |

## 2. Tested in emulation / virtual environments

### 2a. Built image, offline checks (`build/test_image.sh`) — x86-64 host, image mounted
Result on the shipped image `MicroOS-1.0.0.img` (2026-11-27): **75 passed, 0 failed** (`out/test-report.txt`).

* 74 checks: partition table, boot files for the Zero 2 W (`kernel7.img`, `bcm2710-rpi-zero-2-w.dtb`,
  `initramfs7`), `cmdline.txt` / `config.txt` changes, ext4 consistency (`e2fsck -n`), MicroOS files and
  permissions, `mos` user and groups, sudoers syntax (`visudo -c` run with the image's own sudo),
  services enabled, first-boot user wizard masked, required commands present, apt sources restored,
  private signing key absent.
* **ARM software inside the image** (qemu-user): pygame 2.6.1 / SDL 2.32.4 / Python 3.13.5 import,
  every MicroOS module imports, `mos-priv` rejects 5 kinds of invalid input.
* **The MicroOS interface run inside the image under ARM emulation**: boots headless, reaches the lock
  screen, opens and closes all 30 apps, rotates the screen.
  First build: 73/74 passed — Terminal failed because the test chroot lacked `/dev/pts`
  (test environment issue). Fixed in the test, and Terminal now reports a missing pty instead of
  crashing. Shipped image: 30 apps, 0 crashes.

### 2b. Full-system boot of the image in QEMU (`raspi3b` machine)
QEMU's `raspi3b` emulates the BCM2837 (same family as the Zero 2 W's BCM2710A1) but not the
VideoCore display pipeline (vc4 KMS), Wi-Fi, Bluetooth, GPIO or the real SD host timing. The Pi 3
device tree and the 64-bit kernel from the image's boot partition were used (QEMU cannot run the
GPU firmware that normally reads `config.txt`).

Script: `tests/qemu/` (`boot_qemu.sh`, `orchestrate.sh`, `qin.py`). Observed:

| Step | Result |
|---|---|
| Kernel + root filesystem from the image's SD card | ✅ boots (without the initramfs, which waits on hardware QEMU lacks) |
| systemd 257 first boot, hostname `microos` | ✅ |
| `microos-bootcfg.service` | ✅ finished |
| `microos.service` → `mos-session` → MicroOS | ✅ started; pygame 2.6.1 / SDL 2.32.4 |
| Framebuffer backend on `/dev/fb0` (800×480, 32 bpp) | ✅ renders; first-boot wizard shown (screenshot `docs/screenshots/qemu_boot_wizard.png`) |
| Input device hot-plug (USB keyboard + tablet appear after start) | ✅ detected and opened by MicroOS as user `mos` |
| Interface stability marker (failure counter reset after 30 s) | ✅ |
| Typing / clicking through QEMU | ⚠️ not testable: an independent root-level evdev logger also received **no** events — QEMU's emulated USB (dwc2) did not deliver HID input to the guest. Input therefore remains **untested on a booted system**; the event-translation code is covered only by code review |
| Boot time | ≈4 min to MicroOS under full-system emulation (TCG on x86) — **not representative** of a real Pi; not measured on hardware |

Bugs found and fixed through this boot test:

1. **Wrong colours** — the framebuffer used BGR order; MicroOS assumed XRGB. The backend now reads the
   real channel offsets/lengths and pan offset from the kernel (`FBIOGET_VSCREENINFO`); verified
   correct in emulation.
2. **Instant reset when systemd armed the watchdog** — QEMU's BCM2835 power-management model resets
   immediately when the watchdog is armed (real hardware arms a timer). Emulated runs therefore pass
   `systemd.watchdog_sec=off`; the shipped image keeps the 15 s hardware watchdog.
3. **`systemd-firstboot.service`** ran on first boot and could wait for console input on a real
   device → now masked (MicroOS has its own wizard). Checked by `test_image.sh`.
4. Terminal crashed without `/dev/pts` (test chroot) → handled gracefully.

### 2c. Simulator (x86-64, SDL dummy driver) — real MicroOS code, synthetic input
| Test | Coverage | Result |
|---|---|---|
| `tests/test_unit.py` | rotation maths incl. surface/coordinate agreement, calibration solver, metrics, settings persistence/corruption, PIN hashing, calculator evaluator safety, protected paths, Wi-Fi QR escaping/parsing, update packages (valid, wrong key, modified file, modified manifest, extra file, install + rollback), backup/restore, HTML reader | 25/25 pass |
| `tests/test_apps_smoke.py` | 30 apps × {480×320, 320×480, 320×240, 800×480, 480×320 rotated 90°, 1024×600, 480×800}: launch, tap, scroll, back; screenshots | 210 runs, 0 crashes |
| `tests/test_shell_ui.py` | boot animation, lock, PIN entry by keyboard, home, banners, shade, drawer, search, recents, power menu, pages, folder, edit mode, wizard pages, shutdown screen at 5 sizes | pass |
| Camera pipeline (`MOS_CAMERA_TEST=1`) | ffmpeg test source through the real capture code: preview, photo (JPEG written), video (MKV written), camera released on leaving | pass (480×320 and 320×480) |

Screenshots from these runs: `docs/screenshots/`.

## 3. Built but not tested

* Everything touching real hardware: evdev touch/mouse/keyboard/gamepad on real devices, SPI panel
  overlays, backlight sysfs control, framebuffer blanking, GPIO power button, ALSA audio, real UVC
  webcams, Wi-Fi via NetworkManager, Bluetooth pairing, USB drive mount/eject, `vcgencmd`.
* systemd behaviour on device: `microos.service` on tty1 with PAM, restart/escalation in
  `mos-session`, `microos-bootcfg` Wi-Fi file import, early/shutdown splash, watchdog.
* Privileged actions that change the system (`mos-priv` poweroff/reboot/hostname/timezone/wifi/
  apply-update/factory-reset …) — only input validation was tested.
* Raspberry Pi Imager OS customisation (cloud-init) together with MicroOS.
* Performance, memory use and boot time on 512 MB / Cortex-A53 — **not measured**. Numbers from the
  simulator (x86-64) are not representative and are not quoted as device performance.
* `build/pigen/` alternative build path.

## 4. Planned / unsupported

See the *Planned* and *Unsupported* rows in [FEATURES.md](FEATURES.md).

## Hardware test checklist (to run on a real Pi Zero 2 W)

1. Flash, boot: boot animation appears; first-boot wizard completes; second boot reaches lock screen.
2. Display: HDMI 800×480 / 1024×600, a 3.5" SPI panel; layout matches the simulator screenshots.
3. Rotation 0/90/180/270: touch and mouse aligned in each.
4. Touch: tap, long press, drag-scroll, edge back, calibration save/reset.
5. Mouse + keyboard simultaneously with touch; focus navigation.
6. USB webcam: preview, photo, video, unplug/replug while open.
7. Wi-Fi: wizard connect, `microos-wifi.txt` import, Weather/Browser.
8. Bluetooth: pair a keyboard or speaker.
9. USB drive: auto-mount, copy, safe eject.
10. Settings persist across reboot (theme, rotation, PIN, brightness).
11. Restart and shutdown from the power menu; GPIO3 button short/long press and wake.
12. Pull the power during use; next boot recovers (fsck, settings intact).
13. Kill the interface (`sudo pkill -f "python3 -m microos"`) → restarts in 2 s; break it 3× → recovery mode.
14. Install a `.mosupd` from `build/make_update.sh`; force failure → automatic rollback.
15. Measure: boot time to lock screen, idle RAM, RAM with Camera open, frame time while scrolling.
