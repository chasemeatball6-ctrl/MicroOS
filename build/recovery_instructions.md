# MicroOS recovery guide

MicroOS has several layers of protection. Start at the top and work down.

## 1. Automatic protection (nothing to do)

* **Interface crash** — the MicroOS interface runs as a systemd service. If it exits or crashes it is
  restarted within 2 seconds; Linux itself keeps running. A crashing *app* only closes that app and
  shows "*App* stopped — Restart app".
* **Failed update** — if the interface fails to start 3 times after an update, `mos-session`
  automatically switches back to the previous MicroOS version.
* **Repeated failures** — after 3 failed starts (no pending update), MicroOS starts in **recovery
  mode**; if that cannot start either, a **text-mode recovery menu** appears on the screen and is
  controlled with a USB keyboard.
* **Power loss** — settings are written atomically (write + fsync + rename), the database uses
  SQLite WAL, the root filesystem is ext4 with journaling, and `fsck.repair=yes` repairs it at boot.
  A hardware watchdog reboots the Pi if the kernel hangs.

## 2. Recovery mode — how to enter it

| Situation | Method |
|---|---|
| Interface works | Power menu (quick settings → Power, or the power button) → **Recovery** |
| Interface works, settings messed up | Power menu → **Safe mode** (default theme, no startup apps, one boot) |
| Screen / touch not working | On any computer, create an **empty file named `microos-recovery`** on the SD card's boot partition, put the card back, power on |
| Only want safe mode | Create an empty file named `microos-safe` on the boot partition |
| Nothing on screen at all | Create a file named `ssh` on the boot partition, boot, then `ssh mos@microos.local` (password `microos` unless changed) and run `sudo /usr/lib/microos/bin/mos-recovery-tui` |

Recovery mode works with **touch, mouse or keyboard** (Tab / arrow keys move the highlight,
Enter selects, Esc goes back).

## 3. What recovery mode offers

* **Diagnose**: startup diagnosis (failure counter, last error, failed services), disk space,
  memory, display, touch/mouse/keyboard, USB, camera, network, system logs
* **Repair**: repair app configuration (validates settings/home layout, checks the database,
  clears caches), reset interface settings (theme, scaling, touch calibration, home layout),
  restore default theme, schedule a full SD-card check on next boot
* **Restore**: restore a backup (from Backups or a USB drive), reset all MicroOS settings
  (files kept), **reinstall MicroOS** (switch back to the factory 1.0.0 application layer that is
  kept on the card), **factory reset** (erase all user data)
* **Maintenance**: terminal, enable SSH
* **Leave**: Restart normally, Safe mode, Shut down

## 4. Text-mode recovery menu

Appears automatically when even graphical recovery fails, or run it over SSH:

```bash
sudo /usr/lib/microos/bin/mos-recovery-tui
```

Use Up/Down and Enter. It provides the same diagnostics, repairs, rollback, factory version
reinstall, SSH enable, a root shell and restart/shutdown.

## 5. Last resort: re-flash

Copy your files off the card first (the root partition is ext4: readable on Linux, or copy them over
SSH / File Sharing while the Pi still boots). Then flash the image again with Raspberry Pi Imager
(see flash_instructions.md). Backups stored on a USB drive can be restored afterwards in the Backup app.
