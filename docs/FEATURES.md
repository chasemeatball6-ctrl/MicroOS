# MicroOS feature inventory

Generated from `docs/features/*.txt` by `docs/features/generate.py` (also as `docs/features.csv`).

**Status meanings.** *Complete*: implemented in MOS 1.0 and exercised in the simulator / emulated image tests. *Partially complete*: works with stated limits. *Planned*: not implemented. *Unsupported*: not possible or out of scope on this hardware. **No feature has been validated on a physical Raspberry Pi Zero 2 W yet** — hardware validation is tracked in [testing.md](testing.md).

| Status | Count |
|---|---|
| Complete | 1046 |
| Partially complete | 14 |
| Planned | 67 |
| Unsupported | 28 |
| **Total** | **1155** |

## Categories

- [Boot and image](#boot-and-image) (37)
- [System services](#system-services) (27)
- [Architecture and code](#architecture-and-code) (28)
- [Display engine](#display-engine) (43)
- [Rotation](#rotation) (16)
- [Touch](#touch) (35)
- [Mouse](#mouse) (19)
- [Keyboard and gamepad](#keyboard-and-gamepad) (26)
- [On-screen keyboard](#on-screen-keyboard) (16)
- [Home screen](#home-screen) (47)
- [Widgets](#widgets) (17)
- [App drawer and search](#app-drawer-and-search) (17)
- [Lock screen](#lock-screen) (22)
- [Status bar](#status-bar) (16)
- [Navigation](#navigation) (10)
- [Recent apps and multitasking](#recent-apps-and-multitasking) (13)
- [Dialogs and feedback](#dialogs-and-feedback) (19)
- [Notifications](#notifications) (29)
- [Quick settings](#quick-settings) (23)
- [Power management](#power-management) (28)
- [First-boot wizard](#first-boot-wizard) (22)
- [Theming and customisation](#theming-and-customisation) (30)
- [Accessibility (beyond the display, input and theming items above)](#accessibility-(beyond-the-display,-input-and-theming-items-above)) (3)
- [MOS Camera](#mos-camera) (29)
- [MOS Gallery](#mos-gallery) (20)
- [MOS Files](#mos-files) (40)
- [MOS Settings](#mos-settings) (36)
- [MOS Browser](#mos-browser) (17)
- [MOS Notes](#mos-notes) (14)
- [MOS Calculator](#mos-calculator) (11)
- [MOS Clock](#mos-clock) (14)
- [MOS Calendar](#mos-calendar) (13)
- [MOS Music](#mos-music) (16)
- [MOS Video](#mos-video) (15)
- [MOS Terminal](#mos-terminal) (11)
- [MOS QR Scanner](#mos-qr-scanner) (10)
- [MOS QR Generator](#mos-qr-generator) (7)
- [MOS Wi-Fi Manager](#mos-wi-fi-manager) (16)
- [MOS Bluetooth Manager](#mos-bluetooth-manager) (9)
- [MOS Storage Manager](#mos-storage-manager) (9)
- [MOS System Monitor](#mos-system-monitor) (18)
- [MOS Downloads](#mos-downloads) (10)
- [MOS Text Editor](#mos-text-editor) (15)
- [MOS Contacts](#mos-contacts) (11)
- [MOS Weather](#mos-weather) (9)
- [MOS Screenshot](#mos-screenshot) (11)
- [MOS App Manager](#mos-app-manager) (25)
- [MOS Update Center](#mos-update-center) (33)
- [MOS Backup](#mos-backup) (13)
- [MOS Recovery](#mos-recovery) (29)
- [MOS File Sharing](#mos-file-sharing) (16)
- [MOS Clipboard](#mos-clipboard) (9)
- [MOS Device Information](#mos-device-information) (11)
- [MOS App Store](#mos-app-store) (20)
- [Screen Cast (Store app)](#screen-cast-(store-app)) (16)
- [Sketchpad (Store app)](#sketchpad-(store-app)) (5)
- [Unit Converter (Store app)](#unit-converter-(store-app)) (3)
- [Snake (Store app)](#snake-(store-app)) (6)
- [Network and connectivity](#network-and-connectivity) (11)
- [Security and privacy](#security-and-privacy) (18)
- [Performance (Raspberry Pi Zero 2 W)](#performance-(raspberry-pi-zero-2-w)) (18)
- [Documentation](#documentation) (18)

## Boot and image

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0001 | Bootable SD image | Raw .img for the Pi Zero 2 W built from the pinned Raspberry Pi OS Lite armhf base | Complete | 1.0 | microSD |
| MOS-0002 | Compressed image | .img.xz produced with xz -9 | Complete | 1.0 | - |
| MOS-0003 | SHA-256 checksums | Checksums for .img and .img.xz | Complete | 1.0 | - |
| MOS-0004 | Raspberry Pi Imager compatibility | Image selectable through Use custom in Imager | Complete | 1.0 | - |
| MOS-0005 | Imager repository JSON | os_list_microos.json entry for a custom Imager repository | Complete | 1.0 | - |
| MOS-0006 | Pinned base image | Base image URL and SHA-256 fixed in build/config.env | Complete | 1.0 | - |
| MOS-0007 | Base image verification | Build aborts if the base image checksum does not match | Complete | 1.0 | - |
| MOS-0008 | Reproducible build script | build_microos.sh runs tests, build, image tests, compression | Complete | 1.0 | - |
| MOS-0009 | Dependency installer | install_dependencies.sh installs build-host tools | Complete | 1.0 | - |
| MOS-0010 | Chroot configuration | configure_microos.sh configures the image under ARM emulation | Complete | 1.0 | - |
| MOS-0011 | Kernel package hold | Kernel/firmware packages held during the build so boot files stay consistent | Complete | 1.0 | - |
| MOS-0012 | Root filesystem shrinking | Image shrunk to used size plus slack after the build | Complete | 1.0 | - |
| MOS-0013 | First-boot filesystem expansion | Root partition expanded to the full card on first boot (Raspberry Pi OS) | Complete | 1.0 | microSD |
| MOS-0014 | Quiet kernel boot | quiet, loglevel=3, logo hidden, cursor hidden | Complete | 1.0 | Display |
| MOS-0015 | Console moved off tty1 | Kernel console on tty3 so tty1 stays clean for MicroOS | Complete | 1.0 | Display |
| MOS-0016 | Rainbow splash disabled | disable_splash=1 in config.txt | Complete | 1.0 | Display |
| MOS-0017 | Early boot splash | Pre-rendered MicroOS frame painted from a systemd unit before Python starts | Complete | 1.0 | Display |
| MOS-0018 | Boot animation | Logo scale-in, glow pulse, loading bar with sweep | Complete | 1.0 | Display |
| MOS-0019 | Boot status text | Shows MICROOS, tagline and MOS SYSTEM INITIALIZING | Complete | 1.0 | Display |
| MOS-0020 | Real boot steps | Display, touch, USB, camera and service checks run during the animation | Complete | 1.0 | - |
| MOS-0021 | Boot report log | Detected hardware written to the log at boot | Complete | 1.0 | - |
| MOS-0022 | Startup sound | Optional generated startup chime, off by default | Complete | 1.0 | Audio out |
| MOS-0023 | Shutdown screen | Shutting down screen drawn before poweroff | Complete | 1.0 | Display |
| MOS-0024 | Restart screen | Restarting screen drawn before reboot | Complete | 1.0 | Display |
| MOS-0025 | Recovery screen | Recovery screen artwork | Complete | 1.0 | Display |
| MOS-0026 | Update screen | Installing update screen | Complete | 1.0 | Display |
| MOS-0027 | Error screen | Something went wrong screen artwork | Complete | 1.0 | Display |
| MOS-0028 | Shutdown splash service | Splash repainted by systemd late in shutdown | Complete | 1.0 | Display |
| MOS-0029 | Splash per display mode | Splash files regenerated for the current resolution and depth | Complete | 1.0 | Display |
| MOS-0030 | Boot partition README | MICROOS-README.txt explains boot-partition flags | Complete | 1.0 | - |
| MOS-0031 | Boot partition label | FAT partition labelled MICROOS | Complete | 1.0 | - |
| MOS-0032 | pi-gen stage | Alternative pi-gen stage provided (not used for shipped image) | Partially complete | 1.0 | - |
| MOS-0033 | Offline image test suite | test_image.sh runs about 70 checks on the built image | Complete | 1.0 | - |
| MOS-0034 | In-image UI test | Interface booted headless inside the image under ARM emulation | Complete | 1.0 | - |
| MOS-0035 | Boot time measurement on hardware | Measured boot time on a real Pi Zero 2 W | Planned | 1.1+ | Pi Zero 2 W |
| MOS-0036 | Secure boot | Signed boot chain | Unsupported | — | - |
| MOS-0037 | Multi-board images | Images for other Pi models | Unsupported | — | - |

## System services

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0038 | MicroOS systemd service | Interface runs as microos.service on tty1 | Complete | 1.0 | - |
| MOS-0039 | Unprivileged interface | Interface runs as user mos, not root | Complete | 1.0 | - |
| MOS-0040 | Session supervisor | mos-session chooses mode and counts failed starts | Complete | 1.0 | - |
| MOS-0041 | Automatic interface restart | systemd restarts the interface 2 s after any exit | Complete | 1.0 | - |
| MOS-0042 | Unlimited restart attempts | StartLimitIntervalSec=0 so the interface is never abandoned | Complete | 1.0 | - |
| MOS-0043 | Failure escalation | Repeated failures lead to rollback, then recovery, then text recovery | Complete | 1.0 | - |
| MOS-0044 | Stable-run marker | UI reports healthy after 30 s and resets the failure counter | Complete | 1.0 | - |
| MOS-0045 | Hardware watchdog | systemd RuntimeWatchdogSec=15 reboots a hung system | Complete | 1.0 | Pi Zero 2 W |
| MOS-0046 | Boot configuration service | microos-bootcfg handles boot-partition files each boot | Complete | 1.0 | - |
| MOS-0047 | Journald limits | Persistent journal capped at 32 MB | Complete | 1.0 | microSD |
| MOS-0048 | Disabled background timers | apt-daily, man-db and EEPROM update disabled | Complete | 1.0 | - |
| MOS-0049 | Default target | multi-user.target, no display manager | Complete | 1.0 | - |
| MOS-0050 | First-boot user wizard disabled | Raspberry Pi OS userconfig masked | Complete | 1.0 | - |
| MOS-0051 | Privileged helper | mos-priv validates every root action | Complete | 1.0 | - |
| MOS-0052 | Sudo whitelist | mos may run only mos-priv as root | Complete | 1.0 | - |
| MOS-0053 | Logind power key policy | Short press to MicroOS, long press powers off | Complete | 1.0 | GPIO button |
| MOS-0054 | zram swap | Compressed RAM swap from Raspberry Pi OS rpi-swap | Complete | 1.0 | - |
| MOS-0055 | GPU memory reduction | gpu_mem=64 leaves more RAM for apps | Complete | 1.0 | - |
| MOS-0056 | Interface memory guard | MemoryHigh=300M on the interface service | Complete | 1.0 | - |
| MOS-0057 | OOM protection | OOMScoreAdjust keeps the interface alive under memory pressure | Complete | 1.0 | - |
| MOS-0058 | Interface priority | Nice=-5 for responsive input | Complete | 1.0 | - |
| MOS-0059 | Time sync | NTP via systemd-timesyncd when online | Complete | 1.0 | Wi-Fi |
| MOS-0060 | Hostname service | Device name applied as hostname | Complete | 1.0 | - |
| MOS-0061 | mDNS name | name.local on the network via avahi | Complete | 1.0 | Wi-Fi |
| MOS-0062 | Release file | /etc/microos-release with version and build info | Complete | 1.0 | - |
| MOS-0063 | Login banner | /etc/issue and motd identify MicroOS | Complete | 1.0 | - |
| MOS-0064 | SSH maintenance switch | SSH off by default, enabled from Settings or ssh file | Complete | 1.0 | Wi-Fi |

## Architecture and code

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0065 | Modular package layout | core, display, rotation, touch, mouse, interface, launcher, apps, services | Complete | 1.0 | - |
| MOS-0066 | Lazy app loading | App modules imported on first launch only | Complete | 1.0 | - |
| MOS-0067 | App registry | Central catalogue with metadata, categories and needs | Complete | 1.0 | - |
| MOS-0068 | Third-party app discovery | Apps found in ~/.local/share/microos/apps | Complete | 1.0 | - |
| MOS-0069 | Separation of boot and UI | Boot handled by systemd units, UI is a separate process | Complete | 1.0 | - |
| MOS-0070 | Immediate-mode toolkit | All screens recomputed from state each frame | Complete | 1.0 | - |
| MOS-0071 | Event-driven rendering | Frames drawn only on input, animation or timers | Complete | 1.0 | - |
| MOS-0072 | Frame rate cap | 30 fps during animations, 20 fps in power saving | Complete | 1.0 | - |
| MOS-0073 | Move coalescing | Consecutive pointer moves merged to avoid lag | Complete | 1.0 | - |
| MOS-0074 | Thread-safe wakeups | Background tasks wake the main loop safely | Complete | 1.0 | - |
| MOS-0075 | Background task helper | Task objects for blocking work with polled results | Complete | 1.0 | - |
| MOS-0076 | Settings store | Flat key/value settings with defaults | Complete | 1.0 | - |
| MOS-0077 | Atomic settings writes | write, fsync, rename, fsync dir | Complete | 1.0 | microSD |
| MOS-0078 | Deferred settings saves | Slider changes batched before writing | Complete | 1.0 | microSD |
| MOS-0079 | Corrupt settings handling | Damaged file moved aside, defaults used | Complete | 1.0 | - |
| MOS-0080 | SQLite database | Notes, contacts, events, alarms, notifications, clipboard, downloads, crashes | Complete | 1.0 | - |
| MOS-0081 | WAL journal | Database survives power loss | Complete | 1.0 | microSD |
| MOS-0082 | Logging | Journal plus rotating log file | Complete | 1.0 | - |
| MOS-0083 | Simulator window | Run MicroOS in a desktop window for development | Complete | 1.0 | - |
| MOS-0084 | Headless backend | Automated tests and screenshots without a display | Complete | 1.0 | - |
| MOS-0085 | Scripted test driver | Synthetic touch, mouse and key events drive the real shell | Complete | 1.0 | - |
| MOS-0086 | Unit tests | 25 tests for maths, settings, updates, backup, parsers | Complete | 1.0 | - |
| MOS-0087 | App smoke test | Every app at seven resolutions and orientations | Complete | 1.0 | - |
| MOS-0088 | Shell UI test | Lock, PIN, drawer, shade, recents, folders, wizard at five sizes | Complete | 1.0 | - |
| MOS-0089 | Electron-free | No browser engine or desktop environment | Complete | 1.0 | - |
| MOS-0090 | Python bytecode precompiled | .pyc generated at build time for faster start | Complete | 1.0 | - |
| MOS-0091 | Hardware test suite on device | Automated tests running on a real Pi Zero 2 W | Planned | 1.1+ | Pi Zero 2 W |
| MOS-0092 | Translations framework | Translated interface strings | Planned | 1.1+ | - |

## Display engine

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0093 | Framebuffer backend | Draws straight into /dev/fbN via mmap | Complete | 1.0 | Display |
| MOS-0094 | 16-bit framebuffers | RGB565 output for SPI panels | Complete | 1.0 | SPI panel |
| MOS-0095 | 24-bit framebuffers | 24 bpp output | Complete | 1.0 | Display |
| MOS-0096 | 32-bit framebuffers | XRGB8888 output for HDMI | Complete | 1.0 | HDMI |
| MOS-0097 | Stride-aware copying | Handles padded framebuffer lines | Complete | 1.0 | Display |
| MOS-0098 | Automatic framebuffer choice | Prefers an SPI/DSI panel framebuffer over HDMI | Complete | 1.0 | Display |
| MOS-0099 | Manual framebuffer choice | display.fb setting selects a device | Complete | 1.0 | Display |
| MOS-0100 | KMS/DRM backend | Optional SDL kmsdrm fullscreen backend | Partially complete | 1.0 | HDMI |
| MOS-0101 | Console graphics mode | Text console stopped from drawing over the UI | Complete | 1.0 | Display |
| MOS-0102 | Framebuffer blanking | Screen off via FBIOBLANK | Complete | 1.0 | Display |
| MOS-0103 | Display mode change detection | Re-checks the mode every 5 s and relayouts | Complete | 1.0 | Display |
| MOS-0104 | Manual display re-detect | Settings button to re-read the display mode | Complete | 1.0 | Display |
| MOS-0105 | Automatic resolution detection | Resolution read from the framebuffer | Complete | 1.0 | Display |
| MOS-0106 | dp-based scaling | Density-independent units scaled from the short side | Complete | 1.0 | - |
| MOS-0107 | Sub-linear scale | Bigger screens get more room, not just bigger widgets | Complete | 1.0 | - |
| MOS-0108 | Layout classes | compact, normal and large | Complete | 1.0 | - |
| MOS-0109 | Two-pane threshold | List and detail side by side on wide screens | Complete | 1.0 | - |
| MOS-0110 | Portrait layouts | Vertical arrangements when height exceeds width | Complete | 1.0 | - |
| MOS-0111 | Landscape layouts | Horizontal arrangements on wide screens | Complete | 1.0 | - |
| MOS-0112 | 320x240 support | Compact layout verified in simulation | Complete | 1.0 | Display |
| MOS-0113 | 480x320 support | Normal layout verified in simulation | Complete | 1.0 | Display |
| MOS-0114 | 320x480 support | Portrait layout verified in simulation | Complete | 1.0 | Display |
| MOS-0115 | 480x800 support | Tall portrait layout verified in simulation | Complete | 1.0 | Display |
| MOS-0116 | 800x480 support | Large landscape layout verified in simulation | Complete | 1.0 | Display |
| MOS-0117 | 800x600 support | Layout computed for 4:3 screens | Complete | 1.0 | Display |
| MOS-0118 | 1024x600 support | Large two-pane layout verified in simulation | Complete | 1.0 | Display |
| MOS-0119 | 1280x720 support | Supported mode, higher CPU cost | Partially complete | 1.0 | HDMI |
| MOS-0120 | 1920x1080 support | Works but slow to redraw on the Zero 2 W | Partially complete | 1.0 | HDMI |
| MOS-0121 | User display scaling | Small, Default, Large, Larger | Complete | 1.0 | - |
| MOS-0122 | Text size setting | Separate font scale | Complete | 1.0 | - |
| MOS-0123 | Responsive buttons | Button sizes from dp and layout class | Complete | 1.0 | - |
| MOS-0124 | Responsive menus | Menus sized to content and clamped to the screen | Complete | 1.0 | - |
| MOS-0125 | Responsive app windows | Every app receives a content rect each frame | Complete | 1.0 | - |
| MOS-0126 | Fullscreen apps | Camera, scanner and video hide the bars | Complete | 1.0 | - |
| MOS-0127 | Software dimming | Black overlay dims screens without backlight control | Complete | 1.0 | Display |
| MOS-0128 | Backlight brightness | sysfs backlight control where available | Complete | 1.0 | Backlight |
| MOS-0129 | Backlight power off | bl_power used when turning the screen off | Complete | 1.0 | Backlight |
| MOS-0130 | Screen saver | Moving dim clock instead of blanking | Complete | 1.0 | Display |
| MOS-0131 | Magnifier | 2x lens following finger or pointer | Complete | 1.0 | Display |
| MOS-0132 | FPS overlay | Developer frame-time overlay | Complete | 1.0 | - |
| MOS-0133 | E-paper displays | Interactive UI on e-paper | Unsupported | — | - |
| MOS-0134 | Hardware-accelerated compositing | GPU composited rendering | Unsupported | — | - |
| MOS-0135 | Brightness for HDMI monitors | DDC/CI brightness control | Unsupported | — | HDMI |

## Rotation

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0136 | 0 degree rotation | Native panel orientation | Complete | 1.0 | Display |
| MOS-0137 | 90 degree rotation | Clockwise quarter turn | Complete | 1.0 | Display |
| MOS-0138 | 180 degree rotation | Upside down | Complete | 1.0 | Display |
| MOS-0139 | 270 degree rotation | Counter-clockwise quarter turn | Complete | 1.0 | Display |
| MOS-0140 | Software rotation | Canvas rotated during framebuffer copy, works on every panel | Complete | 1.0 | Display |
| MOS-0141 | Manual rotation tile | Quick settings rotate button | Complete | 1.0 | - |
| MOS-0142 | Rotation settings page | Choose any of the four orientations | Complete | 1.0 | - |
| MOS-0143 | Rotation keyboard shortcut | Ctrl+Alt+R | Complete | 1.0 | Keyboard |
| MOS-0144 | Rotation lock | Blocks accidental rotation from tile and shortcut | Complete | 1.0 | - |
| MOS-0145 | Rotation persistence | Orientation applied from the first frame after reboot | Complete | 1.0 | - |
| MOS-0146 | Wizard orientation step | Orientation chosen during setup | Complete | 1.0 | - |
| MOS-0147 | Touch rotation transform | Touch mapped through the same rotation | Complete | 1.0 | Touch |
| MOS-0148 | Mouse rotation handling | Mouse moves in the rotated frame | Complete | 1.0 | Mouse |
| MOS-0149 | Rotation round-trip tests | Unit tests verify logical/physical maps | Complete | 1.0 | - |
| MOS-0150 | Layout recalculation on rotation | All screens relayout immediately | Complete | 1.0 | - |
| MOS-0151 | Automatic rotation sensor | Accelerometer-based auto rotate | Unsupported | — | - |

## Touch

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0152 | evdev touch input | Reads /dev/input touch devices directly | Complete | 1.0 | Touch |
| MOS-0153 | Single-touch panels | ABS_X/ABS_Y + BTN_TOUCH devices | Complete | 1.0 | Touch |
| MOS-0154 | Multitouch protocol B | Slot-based multitouch devices | Complete | 1.0 | Touch |
| MOS-0155 | Absolute pointer devices | USB HID touch reporting as absolute mouse | Complete | 1.0 | Touch |
| MOS-0156 | Touch hot-plug | Devices rescanned every 2 s | Complete | 1.0 | Touch |
| MOS-0157 | Tap | Short touch activates | Complete | 1.0 | Touch |
| MOS-0158 | Double tap | Two taps within the double-tap time | Complete | 1.0 | Touch |
| MOS-0159 | Long press | Hold to open context menus | Complete | 1.0 | Touch |
| MOS-0160 | Adjustable long press | 300 to 1000 ms | Complete | 1.0 | Touch |
| MOS-0161 | Adjustable double tap | 200 to 600 ms | Complete | 1.0 | Touch |
| MOS-0162 | Touch slop | Small movements still count as taps | Complete | 1.0 | Touch |
| MOS-0163 | Drag | Press and move gestures | Complete | 1.0 | Touch |
| MOS-0164 | Swipe velocity | Release velocity measured for flings | Complete | 1.0 | Touch |
| MOS-0165 | Kinetic scrolling | Lists keep moving after a fling | Complete | 1.0 | Touch |
| MOS-0166 | Nested scroll capture | Drags handed to the matching scroll container | Complete | 1.0 | Touch |
| MOS-0167 | Horizontal scrolling | Chips, recents and pages scroll sideways | Complete | 1.0 | Touch |
| MOS-0168 | Pinch gesture | Two-finger scale events | Complete | 1.0 | Multitouch panel |
| MOS-0169 | Pinch zoom in Gallery | Photos zoom with pinch | Complete | 1.0 | Multitouch panel |
| MOS-0170 | Gesture cancel on second finger | Avoids accidental taps during pinch | Complete | 1.0 | Multitouch panel |
| MOS-0171 | Touch calibration | Five-point least-squares affine calibration | Complete | 1.0 | Touch |
| MOS-0172 | Calibration after rotation | Calibration done in physical panel space | Complete | 1.0 | Touch |
| MOS-0173 | Calibration cancel by touch | Cancel works even while calibrating | Complete | 1.0 | Touch |
| MOS-0174 | Calibration reset | Return to identity transform | Complete | 1.0 | Touch |
| MOS-0175 | Swap X and Y | Fix panels with swapped axes | Complete | 1.0 | Touch |
| MOS-0176 | Invert X | Fix mirrored horizontal axis | Complete | 1.0 | Touch |
| MOS-0177 | Invert Y | Fix mirrored vertical axis | Complete | 1.0 | Touch |
| MOS-0178 | Touch follows rotation toggle | For panels not attached to the display | Complete | 1.0 | Touch |
| MOS-0179 | Show touches | Circle drawn at the touch point | Complete | 1.0 | Touch |
| MOS-0180 | Touch test area | Live gesture recognition test in Settings | Complete | 1.0 | Touch |
| MOS-0181 | Touch screen detection in wizard | Wizard reports whether touch was found | Complete | 1.0 | Touch |
| MOS-0182 | Press feedback | Buttons and icons react to presses | Complete | 1.0 | Touch |
| MOS-0183 | Touch-friendly targets | Minimum 40-44 dp targets | Complete | 1.0 | Touch |
| MOS-0184 | Edge back gesture | Swipe in from left or right edge | Complete | 1.0 | Touch |
| MOS-0185 | Palm rejection | Rejecting large contacts | Unsupported | — | - |
| MOS-0186 | Pressure sensitivity | Using touch pressure | Unsupported | — | - |

## Mouse

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0187 | evdev mouse input | Relative USB/Bluetooth mice | Complete | 1.0 | Mouse |
| MOS-0188 | Software pointer | Pointer drawn by MicroOS | Complete | 1.0 | Mouse |
| MOS-0189 | Pointer hides on touch | Pointer disappears when touch is used | Complete | 1.0 | Mouse |
| MOS-0190 | Pointer size | 0.6x to 2.5x | Complete | 1.0 | Mouse |
| MOS-0191 | Pointer speed | 0.3x to 3x | Complete | 1.0 | Mouse |
| MOS-0192 | Pointer acceleration | Faster movement travels further | Complete | 1.0 | Mouse |
| MOS-0193 | Left click | Same as tap | Complete | 1.0 | Mouse |
| MOS-0194 | Right click menus | Right click opens context menus | Complete | 1.0 | Mouse |
| MOS-0195 | Middle click back | Middle button goes back | Complete | 1.0 | Mouse |
| MOS-0196 | Scroll wheel | Scrolls the list under the pointer | Complete | 1.0 | Mouse |
| MOS-0197 | Horizontal wheel | Tilt wheel scrolls sideways | Complete | 1.0 | Mouse |
| MOS-0198 | Natural scrolling | Reverse wheel direction | Complete | 1.0 | Mouse |
| MOS-0199 | Left-handed mode | Swap left and right buttons | Complete | 1.0 | Mouse |
| MOS-0200 | Hover highlight | Buttons, rows and icons highlight on hover | Complete | 1.0 | Mouse |
| MOS-0201 | Drag and drop | Drag icons and sliders with the mouse | Complete | 1.0 | Mouse |
| MOS-0202 | Scrollbars on hover | Scroll indicator visible while using a mouse | Complete | 1.0 | Mouse |
| MOS-0203 | Simultaneous touch and mouse | Both active at once | Complete | 1.0 | Touch + Mouse |
| MOS-0204 | Mouse hot-plug | Mouse can be connected any time | Complete | 1.0 | Mouse |
| MOS-0205 | Mouse cursor themes | Alternative pointer artwork | Planned | 1.1+ | Mouse |

## Keyboard and gamepad

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0206 | evdev keyboard input | USB keyboards read directly | Complete | 1.0 | Keyboard |
| MOS-0207 | US keyboard layout | Letters, digits, symbols with Shift | Complete | 1.0 | Keyboard |
| MOS-0208 | Caps Lock | Toggles capitals | Complete | 1.0 | Keyboard |
| MOS-0209 | Keypad keys | Numeric keypad supported | Complete | 1.0 | Keyboard |
| MOS-0210 | Focus navigation | Tab and arrows move a highlight | Complete | 1.0 | Keyboard |
| MOS-0211 | Focus ring | Accent outline on the focused control | Complete | 1.0 | Keyboard |
| MOS-0212 | Enter to activate | Enter or Space presses the focused control | Complete | 1.0 | Keyboard |
| MOS-0213 | Esc for back | Esc goes back everywhere | Complete | 1.0 | Keyboard |
| MOS-0214 | Super for home | Windows key returns home | Complete | 1.0 | Keyboard |
| MOS-0215 | Menu key for shade | Opens notifications and quick settings | Complete | 1.0 | Keyboard |
| MOS-0216 | Page keys | Page Up/Down scroll and change pages | Complete | 1.0 | Keyboard |
| MOS-0217 | Print Screen | Takes a screenshot | Complete | 1.0 | Keyboard |
| MOS-0218 | Media volume keys | Volume up, down, mute | Complete | 1.0 | Keyboard |
| MOS-0219 | Brightness keys | Brightness up and down | Complete | 1.0 | Keyboard |
| MOS-0220 | Copy and paste shortcuts | Ctrl+C and Ctrl+V in text fields | Complete | 1.0 | Keyboard |
| MOS-0221 | Save shortcut | Ctrl+S in Text Editor | Complete | 1.0 | Keyboard |
| MOS-0222 | Calculator typing | Type expressions on a keyboard | Complete | 1.0 | Keyboard |
| MOS-0223 | Keyboard hot-plug | Keyboard can be connected any time | Complete | 1.0 | Keyboard |
| MOS-0224 | Gamepad navigation | D-pad moves focus, A selects, B goes back | Complete | 1.0 | Gamepad |
| MOS-0225 | Gamepad hat axes | Hat-based D-pads supported | Complete | 1.0 | Gamepad |
| MOS-0226 | Gamepad home and recents | Start and Select buttons | Complete | 1.0 | Gamepad |
| MOS-0227 | Power key handling | Keyboard or GPIO power key opens power menu | Complete | 1.0 | GPIO button |
| MOS-0228 | Long power key press | 3 s hold shuts down safely | Complete | 1.0 | GPIO button |
| MOS-0229 | Non-US keyboard layouts | Other physical layouts | Planned | 1.1+ | Keyboard |
| MOS-0230 | Analog stick navigation | Using analog sticks for focus | Planned | 1.1+ | Gamepad |
| MOS-0231 | Gamepad game API | Game controller access for apps | Planned | 1.1+ | Gamepad |

## On-screen keyboard

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0232 | Virtual keyboard | Full QWERTY on-screen keyboard | Complete | 1.0 | Touch |
| MOS-0233 | Automatic keyboard | Appears for touch input, hides for physical typing | Complete | 1.0 | Touch |
| MOS-0234 | Always or never keyboard | Settings override | Complete | 1.0 | - |
| MOS-0235 | Shift and caps lock | Single shift, double for caps | Complete | 1.0 | Touch |
| MOS-0236 | Symbol pages | Two pages of symbols | Complete | 1.0 | Touch |
| MOS-0237 | Number row on tall screens | Extra row in portrait | Complete | 1.0 | Touch |
| MOS-0238 | Compact keyboard | Shorter keys on tiny landscape screens | Complete | 1.0 | Touch |
| MOS-0239 | Navigation bar hidden for keyboard | Gives tiny screens more room | Complete | 1.0 | Touch |
| MOS-0240 | Key preview bubble | Pressed key shown above the finger | Complete | 1.0 | Touch |
| MOS-0241 | Backspace repeat | Hold to delete repeatedly | Complete | 1.0 | Touch |
| MOS-0242 | Hide keyboard key | Dismiss without losing text | Complete | 1.0 | Touch |
| MOS-0243 | Key click sound | Optional | Complete | 1.0 | Audio out |
| MOS-0244 | Keyboard test field | Try the keyboard in Settings | Complete | 1.0 | - |
| MOS-0245 | Content resizes above keyboard | Apps get a smaller content area | Complete | 1.0 | - |
| MOS-0246 | Word suggestions | Predictive text | Planned | 1.1+ | - |
| MOS-0247 | Swipe typing | Gesture typing | Unsupported | — | - |

## Home screen

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0248 | Home pages | Multiple swipeable pages | Complete | 1.0 | - |
| MOS-0249 | Page indicator | Dots show the current page | Complete | 1.0 | - |
| MOS-0250 | Page snapping | Pages settle with animation | Complete | 1.0 | - |
| MOS-0251 | Page swipe velocity | Fast flings change page | Complete | 1.0 | Touch |
| MOS-0252 | Wheel page switching | Mouse wheel changes page | Complete | 1.0 | Mouse |
| MOS-0253 | Keyboard page switching | Page keys change page | Complete | 1.0 | Keyboard |
| MOS-0254 | Flow-packed grid | Items packed into the grid the screen allows | Complete | 1.0 | - |
| MOS-0255 | Adaptive grid columns | 4 to 8 columns from available width | Complete | 1.0 | - |
| MOS-0256 | Adaptive grid rows | Rows from available height | Complete | 1.0 | - |
| MOS-0257 | Continuation pages | Items that don't fit continue on the next page | Complete | 1.0 | - |
| MOS-0258 | Custom grid via scaling | Display scaling changes the grid density | Complete | 1.0 | - |
| MOS-0259 | App icons on home | Tap to launch | Complete | 1.0 | - |
| MOS-0260 | App labels | Ellipsized names under icons | Complete | 1.0 | - |
| MOS-0261 | Dock | Favourite apps always visible | Complete | 1.0 | - |
| MOS-0262 | Dock app drawer button | Centre button opens all apps | Complete | 1.0 | - |
| MOS-0263 | Side dock in landscape | Vertical dock rail on short landscape screens | Complete | 1.0 | - |
| MOS-0264 | Dock editing | Add or remove dock apps | Complete | 1.0 | - |
| MOS-0265 | Dock limit | Up to six dock apps | Complete | 1.0 | - |
| MOS-0266 | Folders | Group apps into folders | Complete | 1.0 | - |
| MOS-0267 | Folder icon preview | Four mini icons | Complete | 1.0 | - |
| MOS-0268 | Folder popup | Folder opens as a card | Complete | 1.0 | - |
| MOS-0269 | Rename folder | Tap the folder title | Complete | 1.0 | - |
| MOS-0270 | Create folder by drop | Drop an app onto another app | Complete | 1.0 | Touch |
| MOS-0271 | Add to folder by drop | Drop an app onto a folder | Complete | 1.0 | Touch |
| MOS-0272 | Remove from folder | Long-press app inside folder | Complete | 1.0 | - |
| MOS-0273 | Ungroup folder | Turn a folder back into icons | Complete | 1.0 | - |
| MOS-0274 | Edit mode | Long-press empty space or item | Complete | 1.0 | - |
| MOS-0275 | Edit toolbar | Wallpaper, Widgets, New page, Done | Complete | 1.0 | - |
| MOS-0276 | Drag-and-drop icons | Reorder by dragging in edit mode | Complete | 1.0 | Touch |
| MOS-0277 | Drag to dock | Drop an app on the dock to pin it | Complete | 1.0 | Touch |
| MOS-0278 | Drag across pages | Hold at the edge to flip pages | Complete | 1.0 | Touch |
| MOS-0279 | Remove badges | Red X removes items in edit mode | Complete | 1.0 | - |
| MOS-0280 | Item context menu | Open, info, dock, hide, move, remove | Complete | 1.0 | - |
| MOS-0281 | Move to page | Move items to next/previous page | Complete | 1.0 | - |
| MOS-0282 | New page | Add an empty page | Complete | 1.0 | - |
| MOS-0283 | Empty page pruning | Empty pages removed when leaving edit mode | Complete | 1.0 | - |
| MOS-0284 | Hide apps | Hidden apps leave home and drawer | Complete | 1.0 | - |
| MOS-0285 | Unhide apps | From Settings or App Manager | Complete | 1.0 | - |
| MOS-0286 | Add app to home | From the drawer menu | Complete | 1.0 | - |
| MOS-0287 | Double tap to lock | Double tap empty home area locks | Complete | 1.0 | Touch |
| MOS-0288 | Swipe up for drawer | From anywhere on home | Complete | 1.0 | Touch |
| MOS-0289 | Pull down for shade | From the home background | Complete | 1.0 | Touch |
| MOS-0290 | Persistent layout | Layout saved in home.json | Complete | 1.0 | - |
| MOS-0291 | Layout validation | Unknown apps removed at load | Complete | 1.0 | - |
| MOS-0292 | Reset home layout | Restore default arrangement | Complete | 1.0 | - |
| MOS-0293 | Home layout in backups | Included in settings backups | Complete | 1.0 | - |
| MOS-0294 | Default layout | Search, clock and common apps preinstalled | Complete | 1.0 | - |

## Widgets

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0295 | Clock widget | Large clock with date | Complete | 1.0 | - |
| MOS-0296 | Clock widget sizes | 4x2, 2x2, 4x1 | Complete | 1.0 | - |
| MOS-0297 | Calendar widget | Month mini grid with today marked | Complete | 1.0 | - |
| MOS-0298 | Weather widget | Cached forecast, no polling | Complete | 1.0 | - |
| MOS-0299 | Storage widget | Free space with bar | Complete | 1.0 | microSD |
| MOS-0300 | Wi-Fi widget | Connection and signal | Complete | 1.0 | Wi-Fi |
| MOS-0301 | Camera shortcut widget | One-tap camera | Complete | 1.0 | USB camera |
| MOS-0302 | Recent apps widget | Last used apps | Complete | 1.0 | - |
| MOS-0303 | Search bar widget | Opens drawer search | Complete | 1.0 | - |
| MOS-0304 | System stats widget | RAM and temperature | Complete | 1.0 | - |
| MOS-0305 | Add widget | Picker in edit mode | Complete | 1.0 | - |
| MOS-0306 | Widget resizing | Size presets per widget | Complete | 1.0 | - |
| MOS-0307 | Widget auto-collapse | Single-row sizes on short screens | Complete | 1.0 | - |
| MOS-0308 | Widget tap actions | Widgets open their app | Complete | 1.0 | - |
| MOS-0309 | Widget cached data | Disk/RAM values refreshed at most every 10 s | Complete | 1.0 | - |
| MOS-0310 | Third-party widgets | Widgets from installed apps | Planned | 1.1+ | - |
| MOS-0311 | Live photo widget | Photo frame widget | Planned | 1.1+ | - |

## App drawer and search

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0312 | App drawer | All apps alphabetically | Complete | 1.0 | - |
| MOS-0313 | Drawer animation | Slides up from the bottom | Complete | 1.0 | - |
| MOS-0314 | Drag to close drawer | Pull down to dismiss | Complete | 1.0 | Touch |
| MOS-0315 | Category chips | All, Media, Productivity, Tools, Internet, Connectivity, System | Complete | 1.0 | - |
| MOS-0316 | Favourites category | Shown when favourites exist | Complete | 1.0 | - |
| MOS-0317 | Favourite apps | Mark apps as favourites | Complete | 1.0 | - |
| MOS-0318 | Drawer search | Filter apps as you type | Complete | 1.0 | - |
| MOS-0319 | Search by description | Matches app descriptions | Complete | 1.0 | - |
| MOS-0320 | Settings search | Results for settings pages | Complete | 1.0 | - |
| MOS-0321 | Notes search | Matching notes shown | Complete | 1.0 | - |
| MOS-0322 | Contacts search | Matching contacts shown | Complete | 1.0 | - |
| MOS-0323 | Files search shortcut | Opens Files search for the query | Complete | 1.0 | - |
| MOS-0324 | Enter launches first result | Keyboard Enter opens the top app | Complete | 1.0 | Keyboard |
| MOS-0325 | Drawer long-press menu | Open, home, dock, favourite, info, hide | Complete | 1.0 | - |
| MOS-0326 | Adaptive drawer grid | 4 to 8 columns | Complete | 1.0 | - |
| MOS-0327 | Empty search state | No apps found message | Complete | 1.0 | - |
| MOS-0328 | Web search from drawer | Search the web from the drawer | Planned | 1.1+ | Internet |

## Lock screen

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0329 | Lock screen | Shown at boot and after screen off | Complete | 1.0 | - |
| MOS-0330 | Large clock | Size adapts to screen | Complete | 1.0 | - |
| MOS-0331 | Date | Full weekday and date | Complete | 1.0 | - |
| MOS-0332 | Wallpaper with scrim | Dimmed wallpaper | Complete | 1.0 | - |
| MOS-0333 | Notification previews | Up to three on the lock screen | Complete | 1.0 | - |
| MOS-0334 | Hide lock notifications | Setting to hide previews | Complete | 1.0 | - |
| MOS-0335 | Swipe up to unlock | Touch gesture with visual feedback | Complete | 1.0 | Touch |
| MOS-0336 | Click to unlock | Mouse click | Complete | 1.0 | Mouse |
| MOS-0337 | Enter to unlock | Keyboard | Complete | 1.0 | Keyboard |
| MOS-0338 | Landscape lock layout | Clock and notifications side by side | Complete | 1.0 | - |
| MOS-0339 | Optional PIN | 4 to 12 digits | Complete | 1.0 | - |
| MOS-0340 | Salted PIN hash | PIN never stored in plain text | Complete | 1.0 | - |
| MOS-0341 | PIN pad | Large touch keys | Complete | 1.0 | Touch |
| MOS-0342 | PIN by keyboard | Digits, Backspace, Enter | Complete | 1.0 | Keyboard |
| MOS-0343 | Auto-unlock on correct PIN | No need to press OK | Complete | 1.0 | - |
| MOS-0344 | Wrong PIN shake | Visual feedback | Complete | 1.0 | - |
| MOS-0345 | PIN attempt limit | 30 s pause after 5 wrong attempts | Complete | 1.0 | - |
| MOS-0346 | Landscape PIN layout | Info and pad side by side | Complete | 1.0 | - |
| MOS-0347 | Lock now | From quick settings or power menu | Complete | 1.0 | - |
| MOS-0348 | Lock on screen off | Device locks when the screen turns off | Complete | 1.0 | - |
| MOS-0349 | Lock screen camera shortcut | Camera from lock screen | Planned | 1.1+ | USB camera |
| MOS-0350 | Pattern unlock | Draw-pattern unlock | Planned | 1.1+ | Touch |

## Status bar

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0351 | Status bar | Time and indicators on every screen | Complete | 1.0 | - |
| MOS-0352 | 24-hour clock | Optional 12-hour format | Complete | 1.0 | - |
| MOS-0353 | Seconds in clock | Optional | Complete | 1.0 | - |
| MOS-0354 | Notification icons | Icons of apps with notifications | Complete | 1.0 | - |
| MOS-0355 | Wi-Fi signal bars | From /proc without subprocesses | Complete | 1.0 | Wi-Fi |
| MOS-0356 | Wi-Fi off indicator | Shown when disconnected | Complete | 1.0 | Wi-Fi |
| MOS-0357 | Bluetooth indicator | When enabled | Complete | 1.0 | Bluetooth |
| MOS-0358 | Do not disturb indicator | When DND is on | Complete | 1.0 | - |
| MOS-0359 | Power saving indicator | Leaf icon | Complete | 1.0 | - |
| MOS-0360 | Battery indicator | Level and charging, if a driver exists | Partially complete | 1.0 | Battery driver |
| MOS-0361 | Battery percentage | Optional text | Partially complete | 1.0 | Battery driver |
| MOS-0362 | Camera-in-use dot | Green dot while a camera runs | Complete | 1.0 | USB camera |
| MOS-0363 | Recording dot | Red dot during screen recording | Complete | 1.0 | - |
| MOS-0364 | Transparent bar on home | Blends with wallpaper | Complete | 1.0 | - |
| MOS-0365 | Tap or pull to open shade | Status bar opens quick settings | Complete | 1.0 | - |
| MOS-0366 | Hidden in fullscreen apps | Reveal by swipe from top | Complete | 1.0 | - |

## Navigation

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0367 | Three-button navigation | Back, home, recents | Complete | 1.0 | - |
| MOS-0368 | Gesture navigation | Thin handle with swipe gestures | Complete | 1.0 | Touch |
| MOS-0369 | Swipe up for home | Gesture mode | Complete | 1.0 | Touch |
| MOS-0370 | Swipe up and hold for recents | Gesture mode | Complete | 1.0 | Touch |
| MOS-0371 | Edge swipe back | Left or right edge | Complete | 1.0 | Touch |
| MOS-0372 | Back arrow indicator | Shows progress of the back swipe | Complete | 1.0 | Touch |
| MOS-0373 | Long-press home for drawer | Button mode shortcut | Complete | 1.0 | - |
| MOS-0374 | Navigation in fullscreen apps | Bottom edge gesture still works | Complete | 1.0 | Touch |
| MOS-0375 | In-app back stacks | Apps handle back before leaving | Complete | 1.0 | - |
| MOS-0376 | Back closes overlays first | Dialogs, shade, recents, keyboard | Complete | 1.0 | - |

## Recent apps and multitasking

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0377 | Recent apps screen | Cards of running apps | Complete | 1.0 | - |
| MOS-0378 | App thumbnails | Snapshot taken when leaving an app | Complete | 1.0 | - |
| MOS-0379 | Horizontal cards in landscape | Adaptive recents layout | Complete | 1.0 | - |
| MOS-0380 | Vertical cards in portrait | Adaptive recents layout | Complete | 1.0 | - |
| MOS-0381 | Swipe card to close | Swipe away to close an app | Complete | 1.0 | Touch |
| MOS-0382 | Close button | X on each card | Complete | 1.0 | - |
| MOS-0383 | Clear all | Close every app | Complete | 1.0 | - |
| MOS-0384 | Tap to switch | Resume an app | Complete | 1.0 | - |
| MOS-0385 | App state kept in background | Up to four background apps | Complete | 1.0 | - |
| MOS-0386 | LRU app closing | Least recently used closed first | Complete | 1.0 | - |
| MOS-0387 | Camera never in background | Camera apps close when left | Complete | 1.0 | USB camera |
| MOS-0388 | Split screen | Two apps side by side | Unsupported | — | - |
| MOS-0389 | Picture in picture | Floating video | Unsupported | — | - |

## Dialogs and feedback

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0390 | Confirm dialogs | Two-button confirmations | Complete | 1.0 | - |
| MOS-0391 | Danger confirmations | Red action for destructive operations | Complete | 1.0 | - |
| MOS-0392 | Alert dialogs | Single-button messages | Complete | 1.0 | - |
| MOS-0393 | Text prompt dialogs | Text input with keyboard | Complete | 1.0 | - |
| MOS-0394 | Password prompts | Masked input | Complete | 1.0 | - |
| MOS-0395 | Choice dialogs | Scrollable radio list | Complete | 1.0 | - |
| MOS-0396 | Context menus | Positioned at the touch or pointer | Complete | 1.0 | - |
| MOS-0397 | Menu dividers and titles | Structured menus | Complete | 1.0 | - |
| MOS-0398 | Custom dialogs | Dialogs with app-drawn bodies | Complete | 1.0 | - |
| MOS-0399 | Toasts | Short messages at the bottom | Complete | 1.0 | - |
| MOS-0400 | Heads-up banners | Notification banners slide in | Complete | 1.0 | - |
| MOS-0401 | Swipe up to dismiss banner | Touch | Complete | 1.0 | Touch |
| MOS-0402 | Volume and brightness HUD | Overlay when keys are pressed | Complete | 1.0 | - |
| MOS-0403 | Loading spinners | Shown during background work | Complete | 1.0 | - |
| MOS-0404 | Progress bars | Determinate and indeterminate | Complete | 1.0 | - |
| MOS-0405 | Empty states | Icon and explanation when lists are empty | Complete | 1.0 | - |
| MOS-0406 | Scrim and modality | Background blocked behind dialogs | Complete | 1.0 | - |
| MOS-0407 | Esc closes dialogs | Keyboard | Complete | 1.0 | Keyboard |
| MOS-0408 | Haptic feedback | Vibration motor feedback | Unsupported | — | - |

## Notifications

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0409 | Notification center | List in the shade | Complete | 1.0 | - |
| MOS-0410 | Notification history | Stored in SQLite for N days | Complete | 1.0 | - |
| MOS-0411 | History viewer | Settings page with past notifications | Complete | 1.0 | - |
| MOS-0412 | History retention | Old entries pruned at boot | Complete | 1.0 | - |
| MOS-0413 | App notifications | Any app can post | Complete | 1.0 | - |
| MOS-0414 | Notification priorities | Low, normal, high | Complete | 1.0 | - |
| MOS-0415 | Heads-up for important | Banners for normal and high | Complete | 1.0 | - |
| MOS-0416 | Notification sounds | Generated two-tone chime | Complete | 1.0 | Audio out |
| MOS-0417 | Do not disturb | Silences banners and sounds | Complete | 1.0 | - |
| MOS-0418 | Persistent notifications | Ongoing items that can't be swiped away | Complete | 1.0 | - |
| MOS-0419 | Keyed notifications | Repeated events replace older ones | Complete | 1.0 | - |
| MOS-0420 | Tap actions | Notifications open their app or file | Complete | 1.0 | - |
| MOS-0421 | Swipe to dismiss | Swipe sideways | Complete | 1.0 | Touch |
| MOS-0422 | Clear all | Keeps persistent items | Complete | 1.0 | - |
| MOS-0423 | Per-app mute | Turn off notifications per app | Complete | 1.0 | - |
| MOS-0424 | Readable on small screens | Two-line cards, ellipsized | Complete | 1.0 | - |
| MOS-0425 | Low-storage warning | Below 8 percent free | Complete | 1.0 | microSD |
| MOS-0426 | Low-memory warning | When memory reclamation runs | Complete | 1.0 | - |
| MOS-0427 | Wi-Fi status notifications | Connected and disconnected | Complete | 1.0 | Wi-Fi |
| MOS-0428 | USB storage alerts | Drive connected and removed | Complete | 1.0 | USB storage |
| MOS-0429 | Camera connection alerts | Webcam connected and disconnected | Complete | 1.0 | USB camera |
| MOS-0430 | Update notifications | Update installed or failed | Complete | 1.0 | - |
| MOS-0431 | Download complete | From Downloads | Complete | 1.0 | Internet |
| MOS-0432 | Screenshot saved | With tap to view | Complete | 1.0 | - |
| MOS-0433 | Alarm and timer alerts | High priority with sound | Complete | 1.0 | Audio out |
| MOS-0434 | File received | From File Sharing uploads | Complete | 1.0 | Wi-Fi |
| MOS-0435 | Safe mode notice | Persistent notice in safe mode | Complete | 1.0 | - |
| MOS-0436 | Notification grouping | Group by app | Planned | 1.1+ | - |
| MOS-0437 | Notification actions | Reply/action buttons | Planned | 1.1+ | - |

## Quick settings

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0438 | Quick settings panel | Pull-down tile grid | Complete | 1.0 | - |
| MOS-0439 | Expandable panel | One row collapsed, all tiles expanded | Complete | 1.0 | - |
| MOS-0440 | Drag to open | Follows the finger | Complete | 1.0 | Touch |
| MOS-0441 | Drag up to close | Swipe up on the panel | Complete | 1.0 | Touch |
| MOS-0442 | Wi-Fi tile | Toggle radio, long-press for Wi-Fi app | Complete | 1.0 | Wi-Fi |
| MOS-0443 | Bluetooth tile | Toggle power | Complete | 1.0 | Bluetooth |
| MOS-0444 | Rotate tile | Manual 90 degree rotation | Complete | 1.0 | - |
| MOS-0445 | Rotation lock tile | Toggle lock | Complete | 1.0 | - |
| MOS-0446 | Do not disturb tile | Toggle DND | Complete | 1.0 | - |
| MOS-0447 | Power saving tile | Toggle power saving | Complete | 1.0 | - |
| MOS-0448 | Screen timeout tile | Cycle 15 s to never | Complete | 1.0 | - |
| MOS-0449 | Dark theme tile | Toggle light/dark | Complete | 1.0 | - |
| MOS-0450 | Screenshot tile | Capture after closing the panel | Complete | 1.0 | - |
| MOS-0451 | File sharing tile | Start or stop the file server | Complete | 1.0 | Wi-Fi |
| MOS-0452 | Lock tile | Lock immediately | Complete | 1.0 | - |
| MOS-0453 | Power tile | Opens power menu | Complete | 1.0 | - |
| MOS-0454 | Brightness slider | Backlight or software dim | Complete | 1.0 | Display |
| MOS-0455 | Volume slider | When a sound card exists | Complete | 1.0 | Audio out |
| MOS-0456 | Hardware-aware tiles | Tiles hidden when hardware is missing | Complete | 1.0 | - |
| MOS-0457 | Background state probing | Wi-Fi/BT state read without blocking the UI | Complete | 1.0 | - |
| MOS-0458 | Settings shortcut | Gear icon | Complete | 1.0 | - |
| MOS-0459 | Clock and date header | In the panel | Complete | 1.0 | - |
| MOS-0460 | Tile customisation | Reorder or hide tiles | Planned | 1.1+ | - |

## Power management

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0461 | Power menu | Shut down, restart, screen off, lock, safe mode, recovery | Complete | 1.0 | - |
| MOS-0462 | Shutdown confirmation | Always asked | Complete | 1.0 | - |
| MOS-0463 | Restart confirmation | Always asked | Complete | 1.0 | - |
| MOS-0464 | Safe shutdown | Settings saved then systemctl poweroff | Complete | 1.0 | - |
| MOS-0465 | Screen off | Blank display, lock | Complete | 1.0 | Display |
| MOS-0466 | Wake on input | Any touch, click or key wakes | Complete | 1.0 | - |
| MOS-0467 | Wake input swallowed | First input after wake not passed to apps | Complete | 1.0 | - |
| MOS-0468 | Screen timeout | 15 s to 30 min or never | Complete | 1.0 | - |
| MOS-0469 | Dim before off | Screen dims 5 s before timeout | Complete | 1.0 | Display |
| MOS-0470 | Keep screen on | Camera and video keep the screen on | Complete | 1.0 | - |
| MOS-0471 | Brightness persistence | Restored at boot | Complete | 1.0 | Backlight |
| MOS-0472 | Power saving mode | Lower frame rate, powersave governor | Complete | 1.0 | - |
| MOS-0473 | CPU governor control | ondemand or powersave | Complete | 1.0 | Pi Zero 2 W |
| MOS-0474 | Low-memory mode | Automatic below 60 MB available | Complete | 1.0 | - |
| MOS-0475 | Forced low-memory mode | Always on option | Complete | 1.0 | - |
| MOS-0476 | Memory reclamation | Close apps, clear caches, gc | Complete | 1.0 | - |
| MOS-0477 | Battery status | Via Linux power_supply drivers | Partially complete | 1.0 | Battery driver |
| MOS-0478 | GPIO power button | GPIO3 shutdown overlay toggle | Complete | 1.0 | GPIO button |
| MOS-0479 | Wake from halt | GPIO3 press boots a halted Pi | Complete | 1.0 | GPIO button |
| MOS-0480 | Power-latching support | gpio-poweroff overlay documented | Partially complete | 1.0 | Latching circuit |
| MOS-0481 | Short press action | Power menu or screen toggle | Complete | 1.0 | GPIO button |
| MOS-0482 | Physical switch guidance | Option A documented | Complete | 1.0 | Power switch |
| MOS-0483 | Unexpected power-loss recovery | Atomic writes, WAL, fsck.repair | Complete | 1.0 | microSD |
| MOS-0484 | Forced filesystem check | Schedule full fsck next boot | Complete | 1.0 | microSD |
| MOS-0485 | Under-voltage report | vcgencmd throttling flags in System Monitor | Complete | 1.0 | Pi Zero 2 W |
| MOS-0486 | Suspend to RAM | True sleep state | Unsupported | — | - |
| MOS-0487 | Software power-on | Power on without power applied | Unsupported | — | - |
| MOS-0488 | I2C fuel gauges | UPS HATs without kernel drivers | Planned | 1.1+ | Battery board |

## First-boot wizard

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0489 | Setup wizard | Shown on first boot only | Complete | 1.0 | - |
| MOS-0490 | Welcome page | Logo and tagline | Complete | 1.0 | - |
| MOS-0491 | Language page | Stored preference | Partially complete | 1.0 | - |
| MOS-0492 | Time zone page | Searchable zone list | Complete | 1.0 | - |
| MOS-0493 | Time zone applies country | Wi-Fi regulatory domain from zone | Complete | 1.0 | Wi-Fi |
| MOS-0494 | Wi-Fi page | Scan, connect, skip | Complete | 1.0 | Wi-Fi |
| MOS-0495 | Device name page | Sets hostname | Complete | 1.0 | - |
| MOS-0496 | Orientation page | Four orientations with live relayout | Complete | 1.0 | Display |
| MOS-0497 | Touchscreen page | Detection plus alignment target | Complete | 1.0 | Touch |
| MOS-0498 | Calibrate from wizard | Opens calibration | Complete | 1.0 | Touch |
| MOS-0499 | Camera page | Lists webcams, recheck | Complete | 1.0 | USB camera |
| MOS-0500 | Theme page | Dark/light and accent | Complete | 1.0 | - |
| MOS-0501 | PIN page | Optional PIN with confirmation | Complete | 1.0 | - |
| MOS-0502 | Finish page | Summary | Complete | 1.0 | - |
| MOS-0503 | Wizard progress dots | Shows position | Complete | 1.0 | - |
| MOS-0504 | Wizard back and skip | Navigation between pages | Complete | 1.0 | - |
| MOS-0505 | Wizard usable by mouse | Pointer friendly | Complete | 1.0 | Mouse |
| MOS-0506 | Wizard usable by keyboard | Focus navigation | Complete | 1.0 | Keyboard |
| MOS-0507 | Saved immediately | Every choice persisted | Complete | 1.0 | - |
| MOS-0508 | Re-run wizard | From Settings > System | Complete | 1.0 | - |
| MOS-0509 | Headless Wi-Fi file | microos-wifi.txt on the boot partition | Complete | 1.0 | Wi-Fi |
| MOS-0510 | Imager Wi-Fi settings | cloud-init customisation kept working | Partially complete | 1.0 | Wi-Fi |

## Theming and customisation

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0511 | Dark theme | Default | Complete | 1.0 | - |
| MOS-0512 | Light theme | Alternative | Complete | 1.0 | - |
| MOS-0513 | High contrast theme | Black/white/yellow | Complete | 1.0 | - |
| MOS-0514 | Accent colours | Eight accents including electric blue and purple | Complete | 1.0 | - |
| MOS-0515 | Theme presets | Eight ready-made looks | Complete | 1.0 | - |
| MOS-0516 | Procedural wallpapers | Eight generated gradients, no image files | Complete | 1.0 | - |
| MOS-0517 | Image wallpapers | Pictures/Wallpapers and any photo | Complete | 1.0 | - |
| MOS-0518 | Set wallpaper from Gallery | Menu action | Complete | 1.0 | - |
| MOS-0519 | Set wallpaper from Files | Menu action | Complete | 1.0 | - |
| MOS-0520 | Wallpaper thumbnails | Rendered at screen aspect ratio | Complete | 1.0 | - |
| MOS-0521 | Icon shapes | Rounded, circle, square, drop | Complete | 1.0 | - |
| MOS-0522 | Custom icon PNGs | Per-app icon override | Complete | 1.0 | - |
| MOS-0523 | Original icon set | 120+ vector glyphs drawn in code | Complete | 1.0 | - |
| MOS-0524 | Bold text | Accessibility option | Complete | 1.0 | - |
| MOS-0525 | Animation toggle | Turn animations off | Complete | 1.0 | - |
| MOS-0526 | Animation speed | 0.5x to 2x | Complete | 1.0 | - |
| MOS-0527 | Navigation style | Buttons or gestures | Complete | 1.0 | - |
| MOS-0528 | Status bar options | Seconds, battery percentage | Complete | 1.0 | - |
| MOS-0529 | Clock format | 12/24 h | Complete | 1.0 | - |
| MOS-0530 | Lock screen options | Notification previews | Complete | 1.0 | - |
| MOS-0531 | Notification sounds option | On/off | Complete | 1.0 | Audio out |
| MOS-0532 | Keyboard options | On-screen keyboard mode and sound | Complete | 1.0 | - |
| MOS-0533 | Display scaling option | Four sizes | Complete | 1.0 | - |
| MOS-0534 | Startup apps | Apps started after boot | Complete | 1.0 | - |
| MOS-0535 | Restore default appearance | One tap | Complete | 1.0 | - |
| MOS-0536 | Restore all defaults | Settings reset | Complete | 1.0 | - |
| MOS-0537 | Custom boot logo | User-supplied boot logo image | Planned | 1.1+ | - |
| MOS-0538 | Custom fonts | Alternative typefaces | Planned | 1.1+ | - |
| MOS-0539 | Clock styles on lock screen | Alternative lock clock designs | Planned | 1.1+ | - |
| MOS-0540 | Custom notification sounds | Sound files for notifications | Planned | 1.1+ | Audio out |

## Accessibility (beyond the display, input and theming items above)

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0541 | Accessibility settings page | Text, contrast, magnifier, motion, pointer and gesture timing in one place | Complete | 1.0 | - |
| MOS-0542 | Screen reader | Spoken feedback | Planned | 1.1+ | Audio out |
| MOS-0543 | Colour inversion | Invert colours | Planned | 1.1+ | - |

## MOS Camera

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0544 | USB webcam detection | V4L2 capture devices found automatically | Complete | 1.0 | USB camera |
| MOS-0545 | Live preview | Scaled RGB preview via ffmpeg | Complete | 1.0 | USB camera |
| MOS-0546 | Photo capture | Full-resolution JPEG | Complete | 1.0 | USB camera |
| MOS-0547 | Video recording | MJPEG stream copied to MKV, or MJPEG AVI | Complete | 1.0 | USB camera |
| MOS-0548 | Resolution selection | From the camera's reported sizes | Complete | 1.0 | USB camera |
| MOS-0549 | Camera selection | Switch between several webcams | Complete | 1.0 | USB camera |
| MOS-0550 | Preview rotation | 0, 90, 180, 270 | Complete | 1.0 | USB camera |
| MOS-0551 | Mirror preview | Horizontal flip | Complete | 1.0 | USB camera |
| MOS-0552 | Rotation applied to photos | Saved photos match the preview | Complete | 1.0 | USB camera |
| MOS-0553 | Capture timer | 3 s or 10 s countdown | Complete | 1.0 | USB camera |
| MOS-0554 | Flash animation | Visual shutter feedback | Complete | 1.0 | USB camera |
| MOS-0555 | Photo thumbnail | Last photo shown, opens Gallery | Complete | 1.0 | USB camera |
| MOS-0556 | Photo/video mode switch | Labels or swipe | Complete | 1.0 | USB camera |
| MOS-0557 | Recording timer | Elapsed time with red dot | Complete | 1.0 | USB camera |
| MOS-0558 | Fullscreen camera | Bars hidden | Complete | 1.0 | USB camera |
| MOS-0559 | Adaptive controls | Side bar in landscape, bottom bar in portrait | Complete | 1.0 | USB camera |
| MOS-0560 | Camera settings sheet | Resolution, camera, mirror, rotation, info | Complete | 1.0 | USB camera |
| MOS-0561 | Format detection | MJPEG/YUYV via v4l2-ctl | Complete | 1.0 | USB camera |
| MOS-0562 | Error messages | Busy, disconnected, missing ffmpeg | Complete | 1.0 | USB camera |
| MOS-0563 | Automatic reconnection | Preview resumes when the webcam returns | Complete | 1.0 | USB camera |
| MOS-0564 | Resource release | Camera process stopped when leaving the app | Complete | 1.0 | USB camera |
| MOS-0565 | Camera permission | Global camera access switch | Complete | 1.0 | USB camera |
| MOS-0566 | Camera status indicator | Status bar dot | Complete | 1.0 | USB camera |
| MOS-0567 | Keyboard shutter | Space bar | Complete | 1.0 | Keyboard |
| MOS-0568 | Exposure settle | Still capture waits for auto-exposure | Complete | 1.0 | USB camera |
| MOS-0569 | Audio in videos | Recording sound with video | Planned | 1.1+ | USB microphone |
| MOS-0570 | Zoom | Digital zoom | Planned | 1.1+ | USB camera |
| MOS-0571 | CSI camera modules | libcamera cameras | Planned | 1.1+ | CSI camera |
| MOS-0572 | Burst mode | Multiple photos in a row | Planned | 1.1+ | USB camera |

## MOS Gallery

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0573 | Photo grid | Thumbnails of Pictures, Downloads, Videos | Complete | 1.0 | - |
| MOS-0574 | Albums | Filter by folder (Camera, Screenshots, ...) | Complete | 1.0 | - |
| MOS-0575 | Disk thumbnail cache | Generated once in the background | Complete | 1.0 | microSD |
| MOS-0576 | Lazy thumbnail loading | Only visible thumbnails requested | Complete | 1.0 | - |
| MOS-0577 | Fullscreen viewer | Image fitted to screen | Complete | 1.0 | - |
| MOS-0578 | Swipe between photos | Left/right swipe | Complete | 1.0 | Touch |
| MOS-0579 | Arrow keys in viewer | Previous/next photo | Complete | 1.0 | Keyboard |
| MOS-0580 | Double-tap zoom | Toggle 2.5x zoom | Complete | 1.0 | Touch |
| MOS-0581 | Pinch zoom | Multitouch zoom | Complete | 1.0 | Multitouch panel |
| MOS-0582 | Wheel zoom | Mouse wheel zooms | Complete | 1.0 | Mouse |
| MOS-0583 | Pan when zoomed | Drag to move | Complete | 1.0 | Touch |
| MOS-0584 | Rotate view | 90 degree steps | Complete | 1.0 | - |
| MOS-0585 | Delete photo | With confirmation | Complete | 1.0 | - |
| MOS-0586 | Set as wallpaper | From viewer menu | Complete | 1.0 | - |
| MOS-0587 | Photo details | Path, size, date, dimensions | Complete | 1.0 | - |
| MOS-0588 | Show in Files | Open containing folder | Complete | 1.0 | - |
| MOS-0589 | Video items | Open in Video player | Complete | 1.0 | - |
| MOS-0590 | Memory-bounded images | Large photos scaled to 2x screen | Complete | 1.0 | - |
| MOS-0591 | Photo editing | Crop, filters | Planned | 1.1+ | - |
| MOS-0592 | Slideshow | Automatic slideshow | Planned | 1.1+ | - |

## MOS Files

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0593 | Locations screen | Home and standard folders | Complete | 1.0 | - |
| MOS-0594 | SD card summary | Free space with bar | Complete | 1.0 | microSD |
| MOS-0595 | Directory browsing | List with dates and sizes | Complete | 1.0 | - |
| MOS-0596 | Grid view | Icons and image thumbnails | Complete | 1.0 | - |
| MOS-0597 | List/grid toggle | Per session | Complete | 1.0 | - |
| MOS-0598 | Sorting | Name, date, size | Complete | 1.0 | - |
| MOS-0599 | Hidden files toggle | Show dot files | Complete | 1.0 | - |
| MOS-0600 | File search | Recursive name search, 300 results | Complete | 1.0 | - |
| MOS-0601 | File previews | Image thumbnails in grid | Complete | 1.0 | - |
| MOS-0602 | Open by type | Images, audio, video, text, packages | Complete | 1.0 | - |
| MOS-0603 | Text detection | Unknown files opened as text when safe | Complete | 1.0 | - |
| MOS-0604 | New folder | Prompt for a name | Complete | 1.0 | - |
| MOS-0605 | New text file | Opens in Text Editor | Complete | 1.0 | - |
| MOS-0606 | Rename | With collision check | Complete | 1.0 | - |
| MOS-0607 | Copy | Clipboard of paths | Complete | 1.0 | - |
| MOS-0608 | Cut and move | Move on paste | Complete | 1.0 | - |
| MOS-0609 | Paste | Background copy with progress | Complete | 1.0 | - |
| MOS-0610 | Name collision handling | (1), (2) suffixes | Complete | 1.0 | - |
| MOS-0611 | Recursive copy | Folders copied with contents | Complete | 1.0 | - |
| MOS-0612 | Delete | With confirmation, background | Complete | 1.0 | - |
| MOS-0613 | Multi-select | Long-press then tap | Complete | 1.0 | Touch |
| MOS-0614 | Select all | From menu | Complete | 1.0 | - |
| MOS-0615 | Properties | Size, date, permissions | Complete | 1.0 | - |
| MOS-0616 | Copy path | To clipboard | Complete | 1.0 | - |
| MOS-0617 | Protected system paths | System folders can't be deleted or renamed | Complete | 1.0 | - |
| MOS-0618 | Copy into itself prevented | Folder into its own subfolder blocked | Complete | 1.0 | - |
| MOS-0619 | USB drive list | Removable drives with label, size, type | Complete | 1.0 | USB storage |
| MOS-0620 | Automatic USB mounting | Drives mounted on insertion | Complete | 1.0 | USB storage |
| MOS-0621 | Manual mount | Mount a listed partition | Complete | 1.0 | USB storage |
| MOS-0622 | Safe removal | Unmount and power down the drive | Complete | 1.0 | USB storage |
| MOS-0623 | FAT/exFAT/NTFS/ext4 drives | Supported filesystems | Complete | 1.0 | USB storage |
| MOS-0624 | Downloads directory | Standard folder | Complete | 1.0 | - |
| MOS-0625 | Pictures directory | Standard folder | Complete | 1.0 | - |
| MOS-0626 | Videos directory | Standard folder | Complete | 1.0 | - |
| MOS-0627 | Music directory | Standard folder | Complete | 1.0 | - |
| MOS-0628 | Documents directory | Standard folder | Complete | 1.0 | - |
| MOS-0629 | Backups directory | Standard folder | Complete | 1.0 | - |
| MOS-0630 | Root filesystem browsing | Read-only system view | Complete | 1.0 | - |
| MOS-0631 | Zip extraction | Unpack archives | Planned | 1.1+ | - |
| MOS-0632 | Network shares | SMB/NFS browsing | Planned | 1.1+ | Wi-Fi |

## MOS Settings

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0633 | Settings categories | 25 categories | Complete | 1.0 | - |
| MOS-0634 | Two-pane settings | Categories and page side by side on wide screens | Complete | 1.0 | - |
| MOS-0635 | Single-pane settings | Page stack on small screens | Complete | 1.0 | - |
| MOS-0636 | Settings search | Via drawer search index | Complete | 1.0 | - |
| MOS-0637 | Appearance page | Theme, accent, icons, bars, animations | Complete | 1.0 | - |
| MOS-0638 | Wallpapers page | Thumbnail grid | Complete | 1.0 | - |
| MOS-0639 | Themes page | Presets | Complete | 1.0 | - |
| MOS-0640 | Display page | Brightness, timeout, scaling, detected display | Complete | 1.0 | - |
| MOS-0641 | Rotation page | Orientation and options | Complete | 1.0 | - |
| MOS-0642 | Touchscreen page | Calibration, axes, gestures, test area | Complete | 1.0 | Touch |
| MOS-0643 | Mouse page | Speed, size, buttons, scrolling | Complete | 1.0 | Mouse |
| MOS-0644 | Keyboard page | OSK mode, sounds, shortcuts, test field | Complete | 1.0 | - |
| MOS-0645 | Camera page | Access, defaults, device list | Complete | 1.0 | USB camera |
| MOS-0646 | Sound page | Volume, sounds, test | Complete | 1.0 | Audio out |
| MOS-0647 | Network page | Wi-Fi status, IPs, rename, sharing, SSH | Complete | 1.0 | Wi-Fi |
| MOS-0648 | Bluetooth page | Opens Bluetooth manager | Complete | 1.0 | Bluetooth |
| MOS-0649 | Storage page | Usage and shortcuts | Complete | 1.0 | microSD |
| MOS-0650 | Applications page | App Manager, startup apps, hidden apps, layout reset | Complete | 1.0 | - |
| MOS-0651 | Notifications page | DND, sounds, per-app switches, history | Complete | 1.0 | - |
| MOS-0652 | Privacy page | Camera access, clear clipboard/history/caches/location | Complete | 1.0 | - |
| MOS-0653 | Security page | PIN, Linux password, SSH | Complete | 1.0 | - |
| MOS-0654 | Power page | Battery, saver, low memory, timeout, GPIO button, restart/shutdown | Complete | 1.0 | - |
| MOS-0655 | Accessibility page | Text, contrast, magnifier, motion, pointer | Complete | 1.0 | - |
| MOS-0656 | Updates page | Version, Update Center, auto check, server URL | Complete | 1.0 | - |
| MOS-0657 | Backup page | Backup app, automatic backup, last backup | Complete | 1.0 | - |
| MOS-0658 | Recovery page | Recovery tools, resets, factory reset, restart into modes | Complete | 1.0 | - |
| MOS-0659 | System page | Name, language, time zone, time, wizard, restart UI | Complete | 1.0 | - |
| MOS-0660 | About page | Logo, version, developer, device, version history | Complete | 1.0 | - |
| MOS-0661 | Developer options | Hidden until version tapped 7 times | Complete | 1.0 | - |
| MOS-0662 | Developer: backend choice | fb or kmsdrm | Complete | 1.0 | - |
| MOS-0663 | Developer: logs shortcut | Opens system logs | Complete | 1.0 | - |
| MOS-0664 | Developer: reload apps | Rescan installed apps | Complete | 1.0 | - |
| MOS-0665 | Manual time setting | When offline | Complete | 1.0 | - |
| MOS-0666 | Restart interface | Without rebooting Linux | Complete | 1.0 | - |
| MOS-0667 | User profiles | Multiple users | Planned | 1.1+ | - |
| MOS-0668 | Locale formats | Region-specific date/number formats | Planned | 1.1+ | - |

## MOS Browser

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0669 | URL bar | Type addresses | Complete | 1.0 | Internet |
| MOS-0670 | Search from URL bar | Non-URLs searched with DuckDuckGo HTML | Complete | 1.0 | Internet |
| MOS-0671 | Text-mode page rendering | Headings, paragraphs, lists, preformatted text | Complete | 1.0 | Internet |
| MOS-0672 | Tappable links | Links open in the browser | Complete | 1.0 | Internet |
| MOS-0673 | Link context menu | Open, copy, download | Complete | 1.0 | Internet |
| MOS-0674 | Back and forward | History navigation | Complete | 1.0 | Internet |
| MOS-0675 | Reload | Refresh the page | Complete | 1.0 | Internet |
| MOS-0676 | Bookmarks | Add and open bookmarks | Complete | 1.0 | Internet |
| MOS-0677 | Start page | Default bookmarks and explanation | Complete | 1.0 | - |
| MOS-0678 | Charset handling | Decodes declared encodings | Complete | 1.0 | Internet |
| MOS-0679 | Plain text pages | Shown preformatted | Complete | 1.0 | Internet |
| MOS-0680 | Size limit | Pages truncated at 3 MB | Complete | 1.0 | - |
| MOS-0681 | Download page | Hand off to Downloads | Complete | 1.0 | Internet |
| MOS-0682 | Error page | Friendly message offline | Complete | 1.0 | - |
| MOS-0683 | JavaScript | Script execution | Unsupported | — | - |
| MOS-0684 | Full graphical rendering | CSS layout engine | Unsupported | — | - |
| MOS-0685 | Images in pages | Inline images | Planned | 1.1+ | Internet |

## MOS Notes

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0686 | Note list | Pinned first, newest next | Complete | 1.0 | - |
| MOS-0687 | Note editor | Title and multi-line body | Complete | 1.0 | - |
| MOS-0688 | Autosave | Every 5 s and on leaving | Complete | 1.0 | - |
| MOS-0689 | Empty note cleanup | Blank notes deleted | Complete | 1.0 | - |
| MOS-0690 | Search notes | Title and body | Complete | 1.0 | - |
| MOS-0691 | Pin notes | Keep on top | Complete | 1.0 | - |
| MOS-0692 | Note colours | Colour tag cycle | Complete | 1.0 | - |
| MOS-0693 | Delete note | With confirmation | Complete | 1.0 | - |
| MOS-0694 | Copy note | To clipboard | Complete | 1.0 | - |
| MOS-0695 | Two-pane notes | List and editor side by side | Complete | 1.0 | - |
| MOS-0696 | Offline storage | SQLite only | Complete | 1.0 | - |
| MOS-0697 | Open from search | Drawer search opens a note | Complete | 1.0 | - |
| MOS-0698 | Checklists | Tick-box notes | Planned | 1.1+ | - |
| MOS-0699 | Note sharing | Share as QR or file | Planned | 1.1+ | - |

## MOS Calculator

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0700 | Standard keypad | Digits and operators | Complete | 1.0 | - |
| MOS-0701 | Scientific keypad | sin, cos, tan, ln, log, sqrt, power, pi, e, %, factorial, abs | Complete | 1.0 | - |
| MOS-0702 | Landscape scientific layout | Scientific keys beside keypad | Complete | 1.0 | - |
| MOS-0703 | Live result preview | Result shown while typing | Complete | 1.0 | - |
| MOS-0704 | Safe evaluator | AST evaluator without eval | Complete | 1.0 | - |
| MOS-0705 | Auto-close brackets | Missing ) added | Complete | 1.0 | - |
| MOS-0706 | Division by zero message | Clear error text | Complete | 1.0 | - |
| MOS-0707 | Answer recall | ans key | Complete | 1.0 | - |
| MOS-0708 | History | Last 20 calculations | Complete | 1.0 | - |
| MOS-0709 | Keyboard input | Digits, operators, Enter, Backspace | Complete | 1.0 | Keyboard |
| MOS-0710 | Unit conversion | Convert units | Planned | 1.1+ | - |

## MOS Clock

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0711 | Alarms | HH:MM alarms with labels | Complete | 1.0 | - |
| MOS-0712 | Repeating alarms | Weekdays or every day | Complete | 1.0 | - |
| MOS-0713 | One-time alarms | Disable after ringing | Complete | 1.0 | - |
| MOS-0714 | Alarm toggle | Enable/disable switch | Complete | 1.0 | - |
| MOS-0715 | Alarm notification and sound | High priority, wakes the screen | Complete | 1.0 | Audio out |
| MOS-0716 | Timer | Up to 99 h with keypad | Complete | 1.0 | - |
| MOS-0717 | Timer progress ring | Remaining time arc | Complete | 1.0 | - |
| MOS-0718 | Pause and resume timer | Keeps remaining time | Complete | 1.0 | - |
| MOS-0719 | Timer survives closing the app | Checked by the shell | Complete | 1.0 | - |
| MOS-0720 | Stopwatch | Hundredths of a second | Complete | 1.0 | - |
| MOS-0721 | Laps | Lap list | Complete | 1.0 | - |
| MOS-0722 | World clock | Six cities plus local | Complete | 1.0 | - |
| MOS-0723 | Tab bar | Alarm, World, Timer, Stopwatch | Complete | 1.0 | - |
| MOS-0724 | Wake from power-off for alarms | Alarms with the Pi switched off | Unsupported | — | - |

## MOS Calendar

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0725 | Month grid | Week starts Monday | Complete | 1.0 | - |
| MOS-0726 | Today highlight | Ring on today | Complete | 1.0 | - |
| MOS-0727 | Day selection | Tap a day | Complete | 1.0 | - |
| MOS-0728 | Event dots | Days with events marked | Complete | 1.0 | - |
| MOS-0729 | Agenda | Events for the selected day | Complete | 1.0 | - |
| MOS-0730 | Add event | Title and optional time | Complete | 1.0 | - |
| MOS-0731 | Rename and delete events | Context menu | Complete | 1.0 | - |
| MOS-0732 | Month navigation | Buttons and swipe | Complete | 1.0 | Touch |
| MOS-0733 | Jump to today | Toolbar button | Complete | 1.0 | - |
| MOS-0734 | Landscape layout | Grid and agenda side by side | Complete | 1.0 | - |
| MOS-0735 | Calendar widget | On the home screen | Complete | 1.0 | - |
| MOS-0736 | Event reminders | Notifications before events | Planned | 1.1+ | - |
| MOS-0737 | Calendar import | .ics import | Planned | 1.1+ | - |

## MOS Music

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0738 | Music library | Scans Music, Downloads, USB drives | Complete | 1.0 | - |
| MOS-0739 | MP3, OGG, FLAC, WAV | Formats supported by SDL_mixer | Complete | 1.0 | Audio out |
| MOS-0740 | Play and pause | Toggle playback | Complete | 1.0 | Audio out |
| MOS-0741 | Next and previous | Track navigation | Complete | 1.0 | Audio out |
| MOS-0742 | Shuffle | Random order | Complete | 1.0 | Audio out |
| MOS-0743 | Repeat | Repeat current track | Complete | 1.0 | Audio out |
| MOS-0744 | Auto-advance | Plays the next track | Complete | 1.0 | Audio out |
| MOS-0745 | Elapsed time | Position display | Complete | 1.0 | Audio out |
| MOS-0746 | Track length for WAV/OGG | Duration and progress | Partially complete | 1.0 | Audio out |
| MOS-0747 | Background playback | Keeps playing while using other apps | Complete | 1.0 | Audio out |
| MOS-0748 | Landscape player layout | Library and player side by side | Complete | 1.0 | - |
| MOS-0749 | Space to pause | Keyboard | Complete | 1.0 | Keyboard |
| MOS-0750 | No-audio message | Clear error when no output exists | Complete | 1.0 | - |
| MOS-0751 | Open file from Files | Plays the tapped file | Complete | 1.0 | Audio out |
| MOS-0752 | Playlists | Saved playlists | Planned | 1.1+ | - |
| MOS-0753 | Seek bar | Jump within a track | Planned | 1.1+ | Audio out |

## MOS Video

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0754 | Video library | Videos, Downloads, Camera folder, USB | Complete | 1.0 | - |
| MOS-0755 | ffmpeg playback | Decoding in a separate process | Complete | 1.0 | Display |
| MOS-0756 | Scaled decoding | Frames scaled to screen size by ffmpeg | Complete | 1.0 | Display |
| MOS-0757 | Audio playback | ALSA output from ffmpeg | Complete | 1.0 | Audio out |
| MOS-0758 | Silent fallback | Plays without audio when no sound card | Complete | 1.0 | - |
| MOS-0759 | Play/pause | Toggle | Complete | 1.0 | - |
| MOS-0760 | Seek bar | Jump to position | Complete | 1.0 | - |
| MOS-0761 | Double-tap seek | Plus/minus 10 s | Complete | 1.0 | Touch |
| MOS-0762 | Arrow-key seek | Plus/minus 10 s | Complete | 1.0 | Keyboard |
| MOS-0763 | Auto-hiding controls | Tap to show | Complete | 1.0 | - |
| MOS-0764 | Fullscreen playback | Bars hidden | Complete | 1.0 | - |
| MOS-0765 | Keep screen on | During playback | Complete | 1.0 | - |
| MOS-0766 | Error messages | ffmpeg errors shown | Complete | 1.0 | - |
| MOS-0767 | 720p+ H.264 smooth playback | Hardware-decoded HD video | Unsupported | — | - |
| MOS-0768 | Subtitles | Subtitle tracks | Planned | 1.1+ | - |

## MOS Terminal

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0769 | Real shell | bash on a pseudo-terminal | Complete | 1.0 | - |
| MOS-0770 | VT100 subset | Cursor movement and erase sequences | Complete | 1.0 | - |
| MOS-0771 | Window size reporting | TIOCSWINSZ with columns/rows | Complete | 1.0 | - |
| MOS-0772 | Scrollback | 600 lines with wheel and drag | Complete | 1.0 | - |
| MOS-0773 | Extra keys row | Esc, Tab, Ctrl-C, Ctrl-D, arrows, symbols | Complete | 1.0 | Touch |
| MOS-0774 | Ctrl key combinations | From USB keyboard | Complete | 1.0 | Keyboard |
| MOS-0775 | Font size | Smaller/bigger buttons | Complete | 1.0 | - |
| MOS-0776 | Restart shell | After exit | Complete | 1.0 | - |
| MOS-0777 | Blinking cursor | Shows input position | Complete | 1.0 | - |
| MOS-0778 | Full-screen curses apps | vim, top, nano full-screen | Unsupported | — | - |
| MOS-0779 | Colours | ANSI colour rendering | Planned | 1.1+ | - |

## MOS QR Scanner

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0780 | Live camera scanning | Frames decoded with zbar | Complete | 1.0 | USB camera |
| MOS-0781 | Viewfinder | Corner guides | Complete | 1.0 | USB camera |
| MOS-0782 | Decode rate | About twice a second in the background | Complete | 1.0 | USB camera |
| MOS-0783 | URL results | Open in Browser | Complete | 1.0 | USB camera |
| MOS-0784 | Wi-Fi QR results | Join network | Complete | 1.0 | Wi-Fi |
| MOS-0785 | Text results | Copy to clipboard | Complete | 1.0 | USB camera |
| MOS-0786 | Scan again | Restart scanning | Complete | 1.0 | USB camera |
| MOS-0787 | Success sound | Chime on detection | Complete | 1.0 | Audio out |
| MOS-0788 | Camera release | Stops when leaving | Complete | 1.0 | USB camera |
| MOS-0789 | Barcode formats | EAN/UPC via zbar | Partially complete | 1.0 | USB camera |

## MOS QR Generator

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0790 | Text and link QR codes | Rendered by qrencode | Complete | 1.0 | - |
| MOS-0791 | Wi-Fi QR codes | SSID and password | Complete | 1.0 | - |
| MOS-0792 | Current network QR | Fill in the connected network | Complete | 1.0 | Wi-Fi |
| MOS-0793 | Correct escaping | Special characters escaped in Wi-Fi codes | Complete | 1.0 | - |
| MOS-0794 | Save QR image | PNG to Pictures | Complete | 1.0 | - |
| MOS-0795 | Landscape layout | Form and code side by side | Complete | 1.0 | - |
| MOS-0796 | QR from other apps | Contacts, clipboard, Wi-Fi share | Complete | 1.0 | - |

## MOS Wi-Fi Manager

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0797 | Wi-Fi on/off | Radio switch | Complete | 1.0 | Wi-Fi |
| MOS-0798 | Network scan | NetworkManager scan with rescan | Complete | 1.0 | Wi-Fi |
| MOS-0799 | Signal strength | Percent and icon | Complete | 1.0 | Wi-Fi |
| MOS-0800 | Security type | WPA/WPA2/WPA3/open shown | Complete | 1.0 | Wi-Fi |
| MOS-0801 | Connect with password | Password prompt | Complete | 1.0 | Wi-Fi |
| MOS-0802 | Open networks | Connect without password | Complete | 1.0 | Wi-Fi |
| MOS-0803 | Saved networks | Reconnect without password | Complete | 1.0 | Wi-Fi |
| MOS-0804 | Hidden networks | Add by SSID | Complete | 1.0 | Wi-Fi |
| MOS-0805 | Forget network | With confirmation | Complete | 1.0 | Wi-Fi |
| MOS-0806 | Disconnect | From connected menu | Complete | 1.0 | Wi-Fi |
| MOS-0807 | Connection details | IP address and signal | Complete | 1.0 | Wi-Fi |
| MOS-0808 | Share via QR | Opens QR Generator | Complete | 1.0 | Wi-Fi |
| MOS-0809 | Connecting progress | Spinner while connecting | Complete | 1.0 | Wi-Fi |
| MOS-0810 | Regulatory unblock | rfkill unblocked automatically | Complete | 1.0 | Wi-Fi |
| MOS-0811 | 5 GHz networks | Not supported by the hardware | Unsupported | — | - |
| MOS-0812 | Enterprise Wi-Fi | 802.1X networks | Planned | 1.1+ | Wi-Fi |

## MOS Bluetooth Manager

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0813 | Bluetooth power | On/off | Complete | 1.0 | Bluetooth |
| MOS-0814 | Paired devices | List with connection state | Complete | 1.0 | Bluetooth |
| MOS-0815 | Device scan | 8-second discovery | Complete | 1.0 | Bluetooth |
| MOS-0816 | Pairing | Just Works devices | Complete | 1.0 | Bluetooth |
| MOS-0817 | Trust and auto-connect | Trusted after pairing | Complete | 1.0 | Bluetooth |
| MOS-0818 | Connect/disconnect | Per device | Complete | 1.0 | Bluetooth |
| MOS-0819 | Forget device | With confirmation | Complete | 1.0 | Bluetooth |
| MOS-0820 | PIN/passkey pairing UI | On-screen passkey entry | Planned | 1.1+ | Bluetooth |
| MOS-0821 | Bluetooth audio profile control | Selecting A2DP sinks | Planned | 1.1+ | Bluetooth |

## MOS Storage Manager

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0822 | SD card usage | Free, used, total | Complete | 1.0 | microSD |
| MOS-0823 | Usage bar by category | Downloads, Pictures, Videos, Music, Documents, Backups, App data, System | Complete | 1.0 | microSD |
| MOS-0824 | Folder sizes | Per standard folder | Complete | 1.0 | microSD |
| MOS-0825 | Open folder | Jump to Files | Complete | 1.0 | - |
| MOS-0826 | SD card details | Model and capacity | Complete | 1.0 | microSD |
| MOS-0827 | Boot partition free space | Shown separately | Complete | 1.0 | microSD |
| MOS-0828 | USB drive list | Mount or eject | Complete | 1.0 | USB storage |
| MOS-0829 | Clear caches | Thumbnails and temp data | Complete | 1.0 | - |
| MOS-0830 | Storage warning | Red text above 90 percent | Complete | 1.0 | - |

## MOS System Monitor

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0831 | CPU usage graph | 2-minute history | Complete | 1.0 | - |
| MOS-0832 | Memory graph | Used vs total | Complete | 1.0 | - |
| MOS-0833 | Temperature graph | SoC temperature | Complete | 1.0 | Pi Zero 2 W |
| MOS-0834 | CPU frequency | Current MHz | Complete | 1.0 | Pi Zero 2 W |
| MOS-0835 | CPU governor | Shown | Complete | 1.0 | - |
| MOS-0836 | Load average | 1/5/15 min | Complete | 1.0 | - |
| MOS-0837 | Uptime | Since boot | Complete | 1.0 | - |
| MOS-0838 | Swap usage | zram | Complete | 1.0 | - |
| MOS-0839 | Network throughput | Down/up per second | Complete | 1.0 | Wi-Fi |
| MOS-0840 | MicroOS memory | Interface RSS | Complete | 1.0 | - |
| MOS-0841 | Low-memory state | Shown | Complete | 1.0 | - |
| MOS-0842 | Throttling and under-voltage | vcgencmd flags | Complete | 1.0 | Pi Zero 2 W |
| MOS-0843 | Process manager | Top processes by CPU and memory | Complete | 1.0 | - |
| MOS-0844 | End process | For the user's own processes | Complete | 1.0 | - |
| MOS-0845 | Service manager | Status of key services | Complete | 1.0 | - |
| MOS-0846 | Restart service | Whitelisted services via helper | Complete | 1.0 | - |
| MOS-0847 | Sampling only while open | No background polling | Complete | 1.0 | - |
| MOS-0848 | Adaptive graph layout | Three columns on wide screens | Complete | 1.0 | - |

## MOS Downloads

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0849 | URL download | HTTP/HTTPS to Downloads | Complete | 1.0 | Internet |
| MOS-0850 | Progress | Bytes, total, rate | Complete | 1.0 | Internet |
| MOS-0851 | Cancel download | Partial file removed | Complete | 1.0 | Internet |
| MOS-0852 | Unique file names | No overwriting | Complete | 1.0 | - |
| MOS-0853 | Download history | Stored in SQLite | Complete | 1.0 | - |
| MOS-0854 | Re-download | From history | Complete | 1.0 | Internet |
| MOS-0855 | Copy link | From history | Complete | 1.0 | - |
| MOS-0856 | Show in Files | From history | Complete | 1.0 | - |
| MOS-0857 | Completion notification | With file name | Complete | 1.0 | - |
| MOS-0858 | Resume interrupted downloads | HTTP range resume | Planned | 1.1+ | Internet |

## MOS Text Editor

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0859 | Open text files | Up to 2 MB | Complete | 1.0 | - |
| MOS-0860 | Edit with wrapping | Word-wrapped text area | Complete | 1.0 | - |
| MOS-0861 | Cursor movement | Arrows, Home, End, tap to place | Complete | 1.0 | - |
| MOS-0862 | Save | Atomic save with fsync | Complete | 1.0 | microSD |
| MOS-0863 | Save as | Choose path | Complete | 1.0 | - |
| MOS-0864 | New document | Blank buffer | Complete | 1.0 | - |
| MOS-0865 | Unsaved changes marker | Dot in title | Complete | 1.0 | - |
| MOS-0866 | Discard confirmation | Back with unsaved edits asks | Complete | 1.0 | - |
| MOS-0867 | Autosave copy on close | .autosave recovery file | Complete | 1.0 | - |
| MOS-0868 | Recent files | Ten most recent | Complete | 1.0 | - |
| MOS-0869 | Monospace toggle | Monospace or proportional | Complete | 1.0 | - |
| MOS-0870 | Tab key | Inserts four spaces | Complete | 1.0 | Keyboard |
| MOS-0871 | Clipboard | Ctrl+C copies, Ctrl+V pastes | Complete | 1.0 | Keyboard |
| MOS-0872 | Syntax highlighting | Coloured code | Planned | 1.1+ | - |
| MOS-0873 | Find and replace | Search within file | Planned | 1.1+ | - |

## MOS Contacts

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0874 | Contact list | Alphabetical with letter headers | Complete | 1.0 | - |
| MOS-0875 | Favourites | Shown first | Complete | 1.0 | - |
| MOS-0876 | Search contacts | Name, phone, email | Complete | 1.0 | - |
| MOS-0877 | Add contact | Name, phone, email, notes | Complete | 1.0 | - |
| MOS-0878 | Edit contact | Same form | Complete | 1.0 | - |
| MOS-0879 | Delete contact | With confirmation | Complete | 1.0 | - |
| MOS-0880 | Contact details | Avatar initial and fields | Complete | 1.0 | - |
| MOS-0881 | Share as QR vCard | Opens QR Generator | Complete | 1.0 | - |
| MOS-0882 | Two-pane contacts | List and details side by side | Complete | 1.0 | - |
| MOS-0883 | Calling or messaging | Phone functions | Unsupported | — | - |
| MOS-0884 | vCard import | Import .vcf files | Planned | 1.1+ | - |

## MOS Weather

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0885 | City search | open-meteo geocoding | Complete | 1.0 | Internet |
| MOS-0886 | Current conditions | Temperature, description, humidity, wind | Complete | 1.0 | Internet |
| MOS-0887 | Seven-day forecast | Max/min, description, rain chance | Complete | 1.0 | Internet |
| MOS-0888 | Units | Metric or imperial | Complete | 1.0 | - |
| MOS-0889 | Cached forecast | Saved to disk for widget and offline viewing | Complete | 1.0 | - |
| MOS-0890 | Refresh on open | If older than 30 minutes | Complete | 1.0 | Internet |
| MOS-0891 | Forget location | Privacy setting | Complete | 1.0 | - |
| MOS-0892 | Internet dependency label | Clearly marked | Complete | 1.0 | - |
| MOS-0893 | Hourly forecast | Hour-by-hour | Planned | 1.1+ | Internet |

## MOS Screenshot

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0894 | Screenshot now | Saved as PNG | Complete | 1.0 | - |
| MOS-0895 | Delayed screenshot | 3, 5 or 10 s | Complete | 1.0 | - |
| MOS-0896 | Screenshot from quick settings | Tile | Complete | 1.0 | - |
| MOS-0897 | Screenshot key | Print Screen | Complete | 1.0 | Keyboard |
| MOS-0898 | Screenshots folder | Pictures/Screenshots | Complete | 1.0 | - |
| MOS-0899 | Recent screenshots list | Opens Gallery | Complete | 1.0 | - |
| MOS-0900 | Screen recording | 5 fps MJPEG AVI | Complete | 1.0 | - |
| MOS-0901 | Stop recording | From the app | Complete | 1.0 | - |
| MOS-0902 | Recording indicator | Red dot | Complete | 1.0 | - |
| MOS-0903 | Recording stops on resize | Avoids corrupt files | Complete | 1.0 | - |
| MOS-0904 | Audio in recordings | Recording sound | Unsupported | — | - |

## MOS App Manager

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0905 | Installed apps list | System and third-party sections | Complete | 1.0 | - |
| MOS-0906 | App search | Filter by name | Complete | 1.0 | - |
| MOS-0907 | App details | Icon, version, category, description | Complete | 1.0 | - |
| MOS-0908 | App size | Module or folder size | Complete | 1.0 | - |
| MOS-0909 | Launch | Open from details | Complete | 1.0 | - |
| MOS-0910 | Force stop | Close a running app | Complete | 1.0 | - |
| MOS-0911 | Restart app | Stop and relaunch | Complete | 1.0 | - |
| MOS-0912 | Permissions | Camera, internet, audio needs listed | Complete | 1.0 | - |
| MOS-0913 | Camera permission toggle | Global switch | Complete | 1.0 | - |
| MOS-0914 | Hide/show in drawer | Per app | Complete | 1.0 | - |
| MOS-0915 | Favourites | Per app | Complete | 1.0 | - |
| MOS-0916 | Per-app notifications | Mute switch | Complete | 1.0 | - |
| MOS-0917 | Crash information | Last crashes with tracebacks | Complete | 1.0 | - |
| MOS-0918 | Clear crash log | Per app | Complete | 1.0 | - |
| MOS-0919 | Running apps tab | Stop background apps | Complete | 1.0 | - |
| MOS-0920 | Install .mosapp | Native third-party app packages | Complete | 1.0 | - |
| MOS-0921 | Package validation | Manifest, id, module, safe paths | Complete | 1.0 | - |
| MOS-0922 | Uninstall third-party apps | Removes app folder | Complete | 1.0 | - |
| MOS-0923 | Linux package search | apt-cache search | Complete | 1.0 | - |
| MOS-0924 | Linux package install | apt via validated helper | Complete | 1.0 | Internet |
| MOS-0925 | Linux package removal | Only packages installed through MicroOS | Complete | 1.0 | - |
| MOS-0926 | Native vs Linux distinction | Separate tabs and labels | Complete | 1.0 | - |
| MOS-0927 | Android APK support | Running Android apps | Unsupported | — | - |
| MOS-0928 | App store | Online catalogue | Planned | 1.1+ | Internet |
| MOS-0929 | App sandboxing | Per-app isolation | Planned | 1.1+ | - |

## MOS Update Center

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0930 | Current version | Name and number | Complete | 1.0 | - |
| MOS-0931 | Update index check | JSON index from a configured server | Complete | 1.0 | Internet |
| MOS-0932 | No default server | Never contacts a server unless configured | Complete | 1.0 | - |
| MOS-0933 | Available version | With release notes | Complete | 1.0 | Internet |
| MOS-0934 | Download update | With progress | Complete | 1.0 | Internet |
| MOS-0935 | Download checksum | SHA-256 from the index | Complete | 1.0 | - |
| MOS-0936 | Signature verification | Ed25519 via OpenSSL | Complete | 1.0 | - |
| MOS-0937 | Per-file checksums | Every payload file verified | Complete | 1.0 | - |
| MOS-0938 | Extra-file rejection | Unlisted files refused | Complete | 1.0 | - |
| MOS-0939 | Unsafe path rejection | No absolute paths, .., links or devices | Complete | 1.0 | - |
| MOS-0940 | Minimum version check | min_version enforced | Complete | 1.0 | - |
| MOS-0941 | Root re-verification | Helper verifies a private copy again | Complete | 1.0 | - |
| MOS-0942 | Side-by-side install | New version beside the running one | Complete | 1.0 | microSD |
| MOS-0943 | Atomic switch | current symlink replaced atomically | Complete | 1.0 | - |
| MOS-0944 | Write verification | Installed files re-hashed | Complete | 1.0 | - |
| MOS-0945 | Update progress | Stage labels and progress bar | Complete | 1.0 | - |
| MOS-0946 | Update screen | Installing update screen | Complete | 1.0 | Display |
| MOS-0947 | Restart after update | Interface restarts on new version | Complete | 1.0 | - |
| MOS-0948 | Automatic rollback | After 3 failed starts | Complete | 1.0 | - |
| MOS-0949 | Update confirmation | Recorded after 30 s stable | Complete | 1.0 | - |
| MOS-0950 | Manual rollback | Previous version | Complete | 1.0 | - |
| MOS-0951 | Factory version kept | 1.0.0 always available | Complete | 1.0 | - |
| MOS-0952 | Version pruning | Old versions removed | Complete | 1.0 | microSD |
| MOS-0953 | Update history | Install, rollback, results | Complete | 1.0 | - |
| MOS-0954 | Offline install | .mosupd from Downloads or USB | Complete | 1.0 | - |
| MOS-0955 | Open package from Files | Tap .mosupd | Complete | 1.0 | - |
| MOS-0956 | System package updates | apt full-upgrade via helper | Complete | 1.0 | Internet |
| MOS-0957 | Bootloader never touched | Only the app layer is updated | Complete | 1.0 | - |
| MOS-0958 | Update package builder | make_update.sh signs packages | Complete | 1.0 | - |
| MOS-0959 | Signing key management | Keys generated per build, private key never shipped | Complete | 1.0 | - |
| MOS-0960 | Automatic update checks | Scheduled checks | Partially complete | 1.0 | Internet |
| MOS-0961 | Delta updates | Binary diffs | Planned | 1.1+ | - |
| MOS-0962 | Kernel/firmware OTA | Updating the boot partition | Unsupported | — | - |

## MOS Backup

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0963 | Settings and data backup | Config, home layout, database | Complete | 1.0 | - |
| MOS-0964 | Full backup | Plus Documents, Pictures, Music, Videos | Complete | 1.0 | microSD |
| MOS-0965 | Backup to USB | Choose a mounted drive | Complete | 1.0 | USB storage |
| MOS-0966 | Consistent database copy | SQLite online backup API | Complete | 1.0 | - |
| MOS-0967 | Restore backup | With confirmation | Complete | 1.0 | - |
| MOS-0968 | Safe restore | Unsafe archive entries refused | Complete | 1.0 | - |
| MOS-0969 | Previous config kept | config.old before restore | Complete | 1.0 | - |
| MOS-0970 | Interface restart after restore | Loads restored data | Complete | 1.0 | - |
| MOS-0971 | Delete backups | With confirmation | Complete | 1.0 | - |
| MOS-0972 | Automatic weekly backup | Settings and data | Complete | 1.0 | - |
| MOS-0973 | Backup retention | Keep newest N | Complete | 1.0 | - |
| MOS-0974 | Last backup time | Shown | Complete | 1.0 | - |
| MOS-0975 | Encrypted backups | Password-protected archives | Planned | 1.1+ | - |

## MOS Recovery

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-0976 | Recovery app | Diagnostics and repair inside MicroOS | Complete | 1.0 | - |
| MOS-0977 | Graphical recovery mode | Boot straight into Recovery | Complete | 1.0 | Display |
| MOS-0978 | Recovery by boot flag | microos-recovery file on boot partition | Complete | 1.0 | - |
| MOS-0979 | Recovery from power menu | Restart into recovery | Complete | 1.0 | - |
| MOS-0980 | Automatic recovery entry | After repeated failures | Complete | 1.0 | - |
| MOS-0981 | Text-mode recovery | Keyboard-only curses menu | Complete | 1.0 | Keyboard |
| MOS-0982 | Recovery over SSH | Text menu via SSH | Complete | 1.0 | Wi-Fi |
| MOS-0983 | Safe mode | Default theme, no startup apps, one boot | Complete | 1.0 | - |
| MOS-0984 | Safe mode by boot flag | microos-safe file | Complete | 1.0 | - |
| MOS-0985 | Startup diagnosis | Failure counter, last error, failed services | Complete | 1.0 | - |
| MOS-0986 | Disk diagnostics | Usage by mount and folder | Complete | 1.0 | - |
| MOS-0987 | Memory diagnostics | Totals and top processes | Complete | 1.0 | - |
| MOS-0988 | Display diagnostics | Framebuffers, connectors, backlights | Complete | 1.0 | Display |
| MOS-0989 | Input diagnostics | Touch, mouse, keyboard devices | Complete | 1.0 | - |
| MOS-0990 | USB diagnostics | Devices and storage | Complete | 1.0 | - |
| MOS-0991 | Camera diagnostics | Formats per camera | Complete | 1.0 | USB camera |
| MOS-0992 | Network diagnostics | IPs, NM state, gateway ping, DNS | Complete | 1.0 | Wi-Fi |
| MOS-0993 | System logs | Journal for this boot | Complete | 1.0 | - |
| MOS-0994 | Copy reports | To clipboard | Complete | 1.0 | - |
| MOS-0995 | Repair app configuration | Validate settings/layout, DB integrity, clear caches | Complete | 1.0 | - |
| MOS-0996 | Reset interface settings | Theme, scaling, input, layout | Complete | 1.0 | - |
| MOS-0997 | Restore default theme | Theme only | Complete | 1.0 | - |
| MOS-0998 | Reset all settings | Files kept | Complete | 1.0 | - |
| MOS-0999 | Reinstall MicroOS | Switch back to factory app layer | Complete | 1.0 | - |
| MOS-1000 | Factory reset | Erase user data, networks, pairings, password | Complete | 1.0 | - |
| MOS-1001 | Schedule filesystem check | fsck.mode=force once | Complete | 1.0 | microSD |
| MOS-1002 | Leave recovery | Restart normally, safe mode, shut down | Complete | 1.0 | - |
| MOS-1003 | Root shell from recovery | Text menu option | Complete | 1.0 | Keyboard |
| MOS-1004 | Memory test | Full RAM test | Planned | 1.1+ | - |

## MOS File Sharing

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1005 | Local web file server | Standard-library HTTP server | Complete | 1.0 | Wi-Fi |
| MOS-1006 | Folder browsing | Downloads, Pictures, Videos, Music, Documents | Complete | 1.0 | Wi-Fi |
| MOS-1007 | File downloads | From any browser | Complete | 1.0 | Wi-Fi |
| MOS-1008 | Uploads to Downloads | Multipart upload form | Complete | 1.0 | Wi-Fi |
| MOS-1009 | Upload notification | File received | Complete | 1.0 | Wi-Fi |
| MOS-1010 | Access PIN | Random 6-digit PIN per session | Complete | 1.0 | - |
| MOS-1011 | PIN cookie | Remembered in the browser session | Complete | 1.0 | - |
| MOS-1012 | Path confinement | No access outside shared folders | Complete | 1.0 | - |
| MOS-1013 | QR code access | Scan to open | Complete | 1.0 | Wi-Fi |
| MOS-1014 | Address and PIN display | Shown in the app | Complete | 1.0 | Wi-Fi |
| MOS-1015 | Persistent notification | While sharing is on | Complete | 1.0 | - |
| MOS-1016 | Resume after reboot | Restarts if it was on | Complete | 1.0 | - |
| MOS-1017 | Remote system monitoring | Status page and status.json | Complete | 1.0 | Wi-Fi |
| MOS-1018 | Plain-HTTP warning | Shown in the app | Complete | 1.0 | - |
| MOS-1019 | HTTPS | Encrypted sharing | Planned | 1.1+ | - |
| MOS-1020 | SMB sharing | Windows network shares | Planned | 1.1+ | Wi-Fi |

## MOS Clipboard

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1021 | Clipboard history | Last 50 items | Complete | 1.0 | - |
| MOS-1022 | Pin items | Pinned items kept | Complete | 1.0 | - |
| MOS-1023 | Copy again | From history | Complete | 1.0 | - |
| MOS-1024 | Add text manually | Type and copy | Complete | 1.0 | - |
| MOS-1025 | Make QR from item | Opens QR Generator | Complete | 1.0 | - |
| MOS-1026 | Open in Notes | Creates a note | Complete | 1.0 | - |
| MOS-1027 | Delete item | Per item | Complete | 1.0 | - |
| MOS-1028 | Clear history | Keeps pinned | Complete | 1.0 | - |
| MOS-1029 | Duplicate suppression | Same text not stored twice in a row | Complete | 1.0 | - |

## MOS Device Information

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1030 | Device model | From device tree | Complete | 1.0 | Pi Zero 2 W |
| MOS-1031 | Architecture and memory | armv7l and RAM | Complete | 1.0 | - |
| MOS-1032 | SoC temperature | Current | Complete | 1.0 | Pi Zero 2 W |
| MOS-1033 | SD card size | Capacity | Complete | 1.0 | microSD |
| MOS-1034 | Software versions | MicroOS, base, kernel, Python, pygame | Complete | 1.0 | - |
| MOS-1035 | Display information | Resolution, rotation, layout, output, backlight | Complete | 1.0 | Display |
| MOS-1036 | Input devices | Name and type | Complete | 1.0 | - |
| MOS-1037 | Cameras | Name and device node | Complete | 1.0 | USB camera |
| MOS-1038 | USB devices | Product, vendor, IDs | Complete | 1.0 | - |
| MOS-1039 | Network information | Hostname, IPs, radios | Complete | 1.0 | - |
| MOS-1040 | Copy report | To clipboard | Complete | 1.0 | - |

## MOS App Store

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1041 | App Store app | Discover, Installed and Add your own tabs | Complete | 1.0 | - |
| MOS-1042 | Built-in offline catalog | Apps shipped in the image install without internet | Complete | 1.0 | - |
| MOS-1043 | One-tap install | Install copies the app and adds it to the home screen | Complete | 1.0 | - |
| MOS-1044 | Featured app banner | Highlighted app on Discover | Complete | 1.0 | - |
| MOS-1045 | App detail pages | Description, how-to steps, needs, source, size | Complete | 1.0 | - |
| MOS-1046 | Install from .mosapp files | Downloads, Documents and USB drives scanned | Complete | 1.0 | USB storage |
| MOS-1047 | Upload apps from a PC | Via File Sharing upload into Downloads | Complete | 1.0 | Wi-Fi |
| MOS-1048 | Package validation | id, name, module, path traversal, links and size checked | Complete | 1.0 | - |
| MOS-1049 | System id protection | Packages can't replace built-in apps | Complete | 1.0 | - |
| MOS-1050 | Atomic install | Staged folder swapped into place | Complete | 1.0 | - |
| MOS-1051 | Updates | Newer catalog version offered as Update | Complete | 1.0 | - |
| MOS-1052 | Remove apps | With app data | Complete | 1.0 | - |
| MOS-1053 | Per-app data folder | app_data_dir for installed apps | Complete | 1.0 | - |
| MOS-1054 | Unique module loading | Several apps can use main.py without clashing | Complete | 1.0 | - |
| MOS-1055 | Online catalog | Optional HTTPS JSON index with SHA-256 checked downloads | Complete | 1.0 | Internet |
| MOS-1056 | Third-party warning | Shown before installing apps from files | Complete | 1.0 | - |
| MOS-1057 | Packaging tool | build/make_mosapp.sh | Complete | 1.0 | - |
| MOS-1058 | App development guide | docs/app_development.md with a complete example | Complete | 1.0 | - |
| MOS-1059 | Signed third-party apps | Publisher signatures for store apps | Planned | 1.1+ | - |
| MOS-1060 | App sandboxing per store app | Process isolation for third-party apps | Planned | 1.1+ | - |

## Screen Cast (Store app)

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1061 | PC screen casting | Show a PC's screen on the Pi over Wi-Fi | Complete | 1.0 | Wi-Fi |
| MOS-1062 | No PC install | Works from Chrome, Edge or Firefox via getDisplayMedia | Complete | 1.0 | Wi-Fi |
| MOS-1063 | HTTPS with self-signed certificate | Generated on first use; secure context for screen capture | Complete | 1.0 | - |
| MOS-1064 | 4-digit pairing code | Wrong codes refused | Complete | 1.0 | - |
| MOS-1065 | Single sender | Second sender refused while one is casting | Complete | 1.0 | - |
| MOS-1066 | Adaptive JPEG quality | Browser lowers quality when the Pi is slow | Complete | 1.0 | - |
| MOS-1067 | Backpressure | Next frame sent only after the previous is accepted | Complete | 1.0 | - |
| MOS-1068 | Pi-sized frames | Browser scales to the Pi screen before sending | Complete | 1.0 | Display |
| MOS-1069 | Background decoding | Frames decoded off the UI thread | Complete | 1.0 | - |
| MOS-1070 | Fullscreen receiver | Letterboxed, bars hidden while casting | Complete | 1.0 | Display |
| MOS-1071 | Cast overlay | Sender, fps and Stop on tap | Complete | 1.0 | - |
| MOS-1072 | New code | Cut off old senders | Complete | 1.0 | - |
| MOS-1073 | Keep screen on while casting | No timeout during a cast | Complete | 1.0 | - |
| MOS-1074 | Remote control of the PC | Mouse/keyboard back to the PC | Unsupported | — | - |
| MOS-1075 | Audio casting | Sound from the PC | Planned | 1.1+ | Audio out |
| MOS-1076 | Casting from phones | Mobile browsers lack screen capture | Unsupported | — | - |

## Sketchpad (Store app)

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1077 | Finger and mouse drawing | Smooth strokes | Complete | 1.0 | Touch |
| MOS-1078 | Colour palette | Nine colours | Complete | 1.0 | - |
| MOS-1079 | Brush sizes | Four sizes | Complete | 1.0 | - |
| MOS-1080 | Undo | 15 steps | Complete | 1.0 | - |
| MOS-1081 | Save drawing | PNG to Pictures | Complete | 1.0 | - |

## Unit Converter (Store app)

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1082 | Unit categories | Length, weight, temperature, volume, area, speed, data | Complete | 1.0 | - |
| MOS-1083 | Swap units | One tap | Complete | 1.0 | - |
| MOS-1084 | Live result | Updates while typing | Complete | 1.0 | - |

## Snake (Store app)

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1085 | Snake game | Grows when eating, wraps around edges | Complete | 1.0 | - |
| MOS-1086 | Swipe controls | Touch swipes steer | Complete | 1.0 | Touch |
| MOS-1087 | Arrow keys and D-pad | Keyboard and gamepad | Complete | 1.0 | Keyboard |
| MOS-1088 | Adaptive board | Size from the screen | Complete | 1.0 | Display |
| MOS-1089 | Best score | Saved per device | Complete | 1.0 | - |
| MOS-1090 | Speed increase | Faster as you score | Complete | 1.0 | - |

## Network and connectivity

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1091 | NetworkManager integration | All Wi-Fi via nmcli | Complete | 1.0 | Wi-Fi |
| MOS-1092 | Wi-Fi status polling without subprocess | /proc/net/wireless and sysfs | Complete | 1.0 | Wi-Fi |
| MOS-1093 | Hostname changes | hostnamectl plus /etc/hosts | Complete | 1.0 | - |
| MOS-1094 | IP address display | In Settings and Device Info | Complete | 1.0 | Wi-Fi |
| MOS-1095 | Wi-Fi power saving off | Better responsiveness | Complete | 1.0 | Wi-Fi |
| MOS-1096 | SSH maintenance mode | Enable/disable from Settings | Complete | 1.0 | Wi-Fi |
| MOS-1097 | SSH via boot file | Raspberry Pi OS ssh file | Complete | 1.0 | Wi-Fi |
| MOS-1098 | USB Ethernet adapters | Standard Linux drivers via NetworkManager | Partially complete | 1.0 | USB Ethernet |
| MOS-1099 | Wi-Fi hotspot | Access point mode | Planned | 1.1+ | Wi-Fi |
| MOS-1100 | VPN | WireGuard/OpenVPN | Planned | 1.1+ | Wi-Fi |
| MOS-1101 | Mobile data | Cellular modems | Unsupported | — | - |

## Security and privacy

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1102 | Unprivileged UI process | Interface runs as mos | Complete | 1.0 | - |
| MOS-1103 | Validated root helper | Strict action and argument checks | Complete | 1.0 | - |
| MOS-1104 | Secrets on stdin | Passwords never on command lines | Complete | 1.0 | - |
| MOS-1105 | USB-only mount targets | SD card partitions can't be mounted by the UI | Complete | 1.0 | - |
| MOS-1106 | nosuid/nodev/noexec mounts | USB drives mounted safely | Complete | 1.0 | USB storage |
| MOS-1107 | Service whitelist | Only listed services restartable | Complete | 1.0 | - |
| MOS-1108 | Package name validation | apt package names validated | Complete | 1.0 | - |
| MOS-1109 | Update path restriction | Only home or USB .mosupd files | Complete | 1.0 | - |
| MOS-1110 | Root copy before install | No time-of-check/time-of-use window | Complete | 1.0 | - |
| MOS-1111 | Linux password change | For user mos | Complete | 1.0 | - |
| MOS-1112 | Default password warning | Documented and shown in Settings | Complete | 1.0 | - |
| MOS-1113 | No telemetry | No network traffic by default | Complete | 1.0 | - |
| MOS-1114 | Camera indicator | Visible when a camera runs | Complete | 1.0 | USB camera |
| MOS-1115 | Camera kill switch | Privacy setting | Complete | 1.0 | USB camera |
| MOS-1116 | Private key not in image | Verified by image tests | Complete | 1.0 | - |
| MOS-1117 | File sharing PIN | Required for every client | Complete | 1.0 | Wi-Fi |
| MOS-1118 | Full-disk encryption | Encrypted root filesystem | Unsupported | — | - |
| MOS-1119 | Firewall configuration | Built-in firewall UI | Planned | 1.1+ | - |

## Performance (Raspberry Pi Zero 2 W)

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1120 | No desktop environment | Lite base without X11/Wayland session | Complete | 1.0 | - |
| MOS-1121 | Single interface process | Apps run in the shell process | Complete | 1.0 | - |
| MOS-1122 | Lazy imports | Apps load on demand | Complete | 1.0 | - |
| MOS-1123 | Redraw on change only | Idle CPU near zero | Complete | 1.0 | - |
| MOS-1124 | Text render cache | 700-entry LRU | Complete | 1.0 | - |
| MOS-1125 | Icon cache | Supersampled icons cached | Complete | 1.0 | - |
| MOS-1126 | Wallpaper cache | Rendered once per size | Complete | 1.0 | - |
| MOS-1127 | Disk thumbnail cache | Gallery thumbnails on disk | Complete | 1.0 | microSD |
| MOS-1128 | ffmpeg offloading | Video/camera scaling in C | Complete | 1.0 | - |
| MOS-1129 | Preview size cap | 640 px camera preview on big screens | Complete | 1.0 | USB camera |
| MOS-1130 | Background app limit | Four, one in low-memory mode | Complete | 1.0 | - |
| MOS-1131 | Cache clearing under pressure | Text, icons, thumbnails, wallpapers | Complete | 1.0 | - |
| MOS-1132 | Bounded image sizes | Viewer images at most 2x screen | Complete | 1.0 | - |
| MOS-1133 | Animation reduction when low on memory | Low-memory mode | Complete | 1.0 | - |
| MOS-1134 | No network polling | Widgets read cached data | Complete | 1.0 | - |
| MOS-1135 | Measured RAM on hardware | Real memory figures on a Pi Zero 2 W | Planned | 1.1+ | Pi Zero 2 W |
| MOS-1136 | Measured boot time on hardware | Real boot timing | Planned | 1.1+ | Pi Zero 2 W |
| MOS-1137 | GPU-accelerated drawing | OpenGL ES rendering path | Planned | 1.1+ | - |

## Documentation

| ID | Name | Description | Status | Version | Hardware |
|---|---|---|---|---|---|
| MOS-1138 | README | Overview, quick start, building | Complete | 1.0 | - |
| MOS-1139 | Flash instructions | Raspberry Pi Imager guide | Complete | 1.0 | - |
| MOS-1140 | First-boot guide | Wizard walkthrough | Complete | 1.0 | - |
| MOS-1141 | Hardware compatibility guide | Displays, input, camera, power | Complete | 1.0 | - |
| MOS-1142 | USB camera guide | Using and troubleshooting cameras | Complete | 1.0 | - |
| MOS-1143 | Touchscreen guide | Gestures and calibration | Complete | 1.0 | - |
| MOS-1144 | Mouse and keyboard guide | Actions and shortcuts | Complete | 1.0 | - |
| MOS-1145 | Rotation guide | Rotation and adaptive layouts | Complete | 1.0 | - |
| MOS-1146 | Power guide | Shutdown, restart, power button | Complete | 1.0 | - |
| MOS-1147 | Recovery guide | All recovery paths | Complete | 1.0 | - |
| MOS-1148 | Update guide | Packages, signing, rollback | Complete | 1.0 | - |
| MOS-1149 | Troubleshooting guide | Common problems | Complete | 1.0 | - |
| MOS-1150 | Architecture document | Components and boot flow | Complete | 1.0 | - |
| MOS-1151 | Testing report | Tested vs untested | Complete | 1.0 | - |
| MOS-1152 | Feature inventory | This document | Complete | 1.0 | - |
| MOS-1153 | Version history | CHANGELOG | Complete | 1.0 | - |
| MOS-1154 | Progress document | How to resume development | Complete | 1.0 | - |
| MOS-1155 | Screenshots | Simulator screenshots at several sizes | Complete | 1.0 | - |
