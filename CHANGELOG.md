# MicroOS version history

## MOS 1.0 (1.0.0) — 2026-11-27 — first release

* Bootable Raspberry Pi Zero 2 W image based on Raspberry Pi OS Lite 2026-10-06 (Debian 13 trixie, armhf)
* Boot experience: quiet kernel, early MicroOS splash, animated boot screen with real hardware detection,
  shutdown / restart / recovery / update / error screens
* Framebuffer display engine with automatic mode detection, 0/90/180/270° rotation, adaptive dp layout system
* Universal input layer: touch (multitouch, pinch), mouse (software pointer), keyboard, gamepad, power key;
  5-point touch calibration
* Shell: lock screen with PIN, home pages, dock, folders, 9 widget types, drag-and-drop edit mode, app drawer
  with categories and search, notification shade with expandable quick settings, recents, 3-button and
  gesture navigation, on-screen keyboard, dialogs, toasts, magnifier
* 30 system apps (see README)
* First-boot wizard, Settings with 25 categories, notifications with history and Do Not Disturb
* Power: screen timeout/dim/off, backlight or software dimming, power saving, low-memory mode, GPIO power button
* Signed `.mosupd` updates with A/B app-layer versions and automatic rollback; apt system updates
* Recovery: crash-restart supervisor, safe mode, graphical and text-mode recovery, backups, factory reset
* MOS App Store: offline catalog (Screen Cast, Sketchpad, Unit Converter, Snake), `.mosapp` install from files, optional online catalog
* Screen Cast: show a PC screen on the Pi from a browser, no PC install
* Tablet mode for big landscape screens: taskbar, floating drawer and quick settings, centred layouts
* Smaller image: unused kernels, PC Wi-Fi firmware, translations and manuals removed
* Reproducible image build (`build/build_microos.sh`) with offline image test suite
