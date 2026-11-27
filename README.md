# MicroOS (MOS)

**A SMALL OS. A BIG EXPERIENCE.**

MicroOS is a bootable, Android-inspired operating system for the **Raspberry Pi Zero 2 W**.
Flash the image to a microSD card, insert it, connect a display and power — the Pi boots
straight into the MicroOS boot animation, lock screen and a smartphone-style interface.
No Python, terminal or scripts are needed on the device.

* Product: **MicroOS** · Short name: **MOS** · Version: **MOS 1.0 (1.0.0)** · Developer: **MicroOS Team**
* Base: Raspberry Pi OS Lite 32-bit (armhf), Debian 13 "trixie" — minimal services, no desktop environment
* Interface: MicroOS shell written in Python + pygame (SDL2), drawing directly to the Linux framebuffer
* One OS, one hardware target, many screens: 320×240 up to 1024×600 and beyond, any rotation

> MicroOS is an independent project. It is *inspired by* smartphone interfaces; it is not Android,
> cannot run Android apps (APK), and is not affiliated with Google or Raspberry Pi Ltd.

---

## Quick start

1. Get `MicroOS-1.0.0.img.xz` (see [Building](#building-the-image) — or the release you were given).
2. Open **Raspberry Pi Imager** → *Choose Device*: Raspberry Pi Zero 2 W → *Choose OS*: **Use custom** → select the `.img.xz`.
3. Choose your microSD card → *Next*. You can skip OS customisation (or use it only for Wi-Fi).
4. Insert the card into the Pi Zero 2 W, connect the display (and USB hub with camera / mouse / keyboard).
5. Connect power. The MicroOS boot animation appears, then the **setup wizard** (first boot only),
   then the lock screen on every later boot.

Full guide: [build/flash_instructions.md](build/flash_instructions.md) · First boot: [docs/first_boot.md](docs/first_boot.md)

## Release files (MOS 1.0.0)

| File | Size | SHA-256 |
|---|---|---|
| `MicroOS-1.0.0.img.xz` | 610 MiB | `77eb7fbcf45aaaa3cddb109828decc42943abff57a58745fdeca33f807073465` |
| `MicroOS-1.0.0.img` | 3.5 GiB (needs an 8 GB+ card) | `fc4ae32986c08bf9bfb8231beb035deb61f92edec27b661ba6c8cee5f011c4c2` |

Built by `build/build_microos.sh` from Raspberry Pi OS Lite 2026-10-06 (armhf). Image test suite:
75/75 passed. **Not yet tested on physical Raspberry Pi Zero 2 W hardware** — see
[docs/testing.md](docs/testing.md) for exactly what was and wasn't verified.

## What you get

| Area | Highlights |
|---|---|
| Shell | lock screen (+PIN), home pages, dock, folders, widgets, app drawer with categories and universal search, notification shade with expandable quick settings, recent apps, 3-button or gesture navigation, power menu, on-screen keyboard |
| Adaptive display | automatic resolution detection, dp-based scaling that *reorganises* layouts (grid columns, two-pane settings, side dock, camera controls side/bottom), 0/90/180/270° rotation with aligned touch and mouse, calibration, scaling, text size |
| Input | touch (tap, double tap, long press, swipe, drag, kinetic scroll, pinch), mouse (pointer, right-click menus, wheel, hover, drag), USB keyboard and gamepad focus navigation — simultaneously |
| App Store | built-in catalog that installs offline in one tap (Screen Cast, Sketchpad, Unit Converter, Snake), install your own `.mosapp` apps from Downloads/USB/PC upload, optional online catalog — guide: [docs/app_development.md](docs/app_development.md) |
| Screen Cast | show your PC's screen on the Pi from Chrome/Edge/Firefox — nothing to install on the PC |
| Apps (31) | Camera, Gallery, Files, Settings, Browser, Notes, Calculator, Clock, Calendar, Music, Video, Terminal, QR Scanner, QR Generator, Wi-Fi, Bluetooth, Storage, System Monitor, Downloads, Text Editor, Contacts, Weather, Screenshot, App Manager, Update Center, Backup, Recovery, File Sharing, Clipboard, Device Info, App Store |
| System | first-boot wizard, notifications + history + DND, screen timeout/dim/off, brightness (backlight or software dimming), power saving, low-memory mode, GPIO power button, signed updates with automatic rollback, crash-restart supervisor, safe mode, graphical + keyboard-only recovery, backups, factory reset |

Feature inventory (1,000+ items with honest status): [docs/FEATURES.md](docs/FEATURES.md)

## Documentation

| Topic | File |
|---|---|
| Flashing with Raspberry Pi Imager | [build/flash_instructions.md](build/flash_instructions.md) |
| First boot / setup wizard | [docs/first_boot.md](docs/first_boot.md) |
| Hardware compatibility guide | [docs/hardware.md](docs/hardware.md) |
| USB camera | [docs/camera.md](docs/camera.md) |
| Touchscreen | [docs/touchscreen.md](docs/touchscreen.md) |
| Mouse & keyboard | [docs/mouse.md](docs/mouse.md) |
| Rotation & displays | [docs/rotation.md](docs/rotation.md) |
| Shutdown, restart, power button | [docs/power.md](docs/power.md) |
| Recovery | [build/recovery_instructions.md](build/recovery_instructions.md) |
| Updates | [docs/updates.md](docs/updates.md) |
| Troubleshooting | [docs/troubleshooting.md](docs/troubleshooting.md) |
| Architecture | [docs/architecture.md](docs/architecture.md) |
| Testing — what was and was not tested | [docs/testing.md](docs/testing.md) |
| Version history | [CHANGELOG.md](CHANGELOG.md) |
| Development progress / how to resume | [PROGRESS.md](PROGRESS.md) |

## Building the image

Source code and the image are separate deliverables: this repository is the source; the build turns it into
`out/MicroOS-1.0.0.img(.xz)`.

Requirements: a Linux PC (Debian/Ubuntu, x86_64 or arm64, WSL2 works) with ~8 GB free disk, root access and internet.

```bash
sudo build/install_dependencies.sh
```

```bash
sudo build/build_microos.sh
```

The build downloads the pinned Raspberry Pi OS Lite image (verified by SHA-256), installs MicroOS and its packages
inside an emulated ARM chroot, configures boot files, shrinks the image, runs the offline image test suite
(`build/test_image.sh`) and writes `.img`, `.img.xz`, SHA-256 files and `os_list_microos.json` (Raspberry Pi Imager
repository entry) to `out/`. Expect 20–60 minutes depending on the PC and network.

Try the interface on a PC without hardware (simulator window):

```bash
python3 -m microos --backend window --size 480x320 --home /tmp/mos-sim
```

Run the tests:

```bash
python3 -m unittest discover -s tests -p 'test_unit*.py'
```

```bash
python3 tests/test_apps_smoke.py
```

## Repository layout

```
MicroOS/
├── microos/                 the MicroOS application layer (installed to /usr/lib/microos/versions/<ver>)
│   ├── core/                settings, input layer, logging, privileged-helper client, clipboard, keymap
│   ├── display/             framebuffer / KMS / window / headless backends, adaptive metrics
│   ├── rotation/            rotation + touch calibration maths
│   ├── touch/  mouse/       evdev input devices, software pointer
│   ├── interface/           immediate-mode UI toolkit, text, icons, on-screen keyboard, text area
│   ├── launcher/            shell: home, drawer, lock, shade, recents, nav, boot animation, wizard, dialogs
│   ├── settings/            Settings app, form builder, touch calibration
│   ├── applications/        the other 29 system apps + app registry
│   ├── notifications/  power/  hardware/  storage/  network/  camera/  updates/  recovery/  database/  themes/
├── rootfs/                  files copied into the image (systemd units, mos-session, mos-priv, sudoers, udev…)
├── boot/                    boot-partition additions (config.txt section, README, Wi-Fi example)
├── build/                   build_microos.sh, install_dependencies.sh, create_image.sh, configure_microos.sh,
│                            test_image.sh, make_update.sh, flash/recovery instructions, pi-gen stage
├── tests/                   unit tests, simulator, UI/app smoke tests, in-image smoke test
├── docs/                    guides, feature inventory, screenshots
├── assets/  wallpapers/     artwork (logo SVG); built-in wallpapers are generated in code
```

## License

MicroOS source code: MIT (see [LICENSE](LICENSE)). The image contains Raspberry Pi OS / Debian packages under
their own licenses.
