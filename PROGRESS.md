# MicroOS development progress

Status as of MOS 1.0.0 (2026-11-27).

## Completed components

| Component | Where | Verified by |
|---|---|---|
| Core runtime (settings, logging, priv client, clipboard, keymap, input layer) | `microos/core` | unit tests, simulator |
| Display backends (fb, kmsdrm, window, headless), adaptive metrics | `microos/display` | simulator at 7 sizes; fb path in emulated Pi boot |
| Rotation + calibration maths | `microos/rotation` | unit tests |
| evdev touch/mouse/keyboard/gamepad/power key | `microos/touch`, `microos/mouse`, `core/input.py` | code review only (needs hardware) |
| UI toolkit, icons, on-screen keyboard, text area | `microos/interface` | simulator tests |
| Shell: boot animation, wizard, lock/PIN, home, widgets, drawer, search, shade, recents, nav, power menu, dialogs | `microos/launcher` | `tests/test_shell_ui.py` at 5 sizes |
| 30 system apps + Settings | `microos/applications`, `microos/settings` | `tests/test_apps_smoke.py` at 7 size/rotation combos; in-image smoke test |
| Services: notifications, power, hardware monitor, storage, network, camera, updates, recovery, backup | various | unit tests + simulator; camera with ffmpeg test source |
| OS integration: systemd units, mos-session, mos-priv, mos-bootcfg, mos-splash, sudoers, udev, logind, journald, watchdog | `rootfs/` | image tests (structure, mos-priv input validation) |
| Image build pipeline | `build/` | real image built and tested in this environment |
| Documentation + 1,105-item feature inventory | `docs/`, `README.md`, `build/*.md` | — |

## Unfinished / known gaps

* **No test on physical Raspberry Pi Zero 2 W hardware** (not available to the build environment).
  Highest-risk untested paths: evdev input on real panels, SPI display overlays, backlight sysfs,
  GPIO power button, real webcam formats, ALSA audio, Wi-Fi/Bluetooth via nmcli/bluetoothctl,
  performance and memory on 512 MB.
* Planned features are listed with status *Planned* in `docs/FEATURES.md` (e.g. CSI cameras,
  screen reader, translations, non-US keyboard layouts, PIN Bluetooth pairing UI).
* `build/pigen/` stage has not been run.

## Build errors encountered and fixed

* Raspbian mirror has no HTTPS; restricted build networks need `MOS_APT_MIRROR` (HTTPS mirror) and
  `MOS_APT_HTTPS=1` — supported by `create_image.sh`.
* Container without vfat kernel support → boot partition edited with mtools (no mount needed).
* No partition device nodes for loop devices → loop devices attached with `--offset/--sizelimit`.
* In-image smoke test: Terminal failed because the test chroot lacked `/dev/pts` → test fixed and
  Terminal now reports the error instead of crashing.

## How to resume

1. Read `docs/architecture.md`.
2. Run the simulator: `python3 -m microos --backend window --size 480x320 --home /tmp/mos`.
3. Run tests: `python3 -m unittest discover -s tests -p 'test_unit*.py'`, `python3 tests/test_apps_smoke.py`,
   `python3 tests/test_shell_ui.py`.
4. Build: `sudo build/install_dependencies.sh` then `sudo build/build_microos.sh`.
5. Next exact steps: flash the image to a Pi Zero 2 W and work through the hardware checklist in
   `docs/testing.md`, fixing anything that fails; then tackle *Planned* items by priority.
