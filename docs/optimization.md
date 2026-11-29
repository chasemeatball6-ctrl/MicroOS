# MicroOS optimisation for the Raspberry Pi Zero 2 W (1.0.5)

## 1. Analysis of the system (1.0.4)

Found with `mos-report` (boot/memory/CPU/disk report), `systemd-analyze`, the package database
and profiling of the interface:

| Area | Finding |
|---|---|
| Boot | `cloud-init` ran at every boot (20–50 s in emulation) only for Raspberry Pi Imager customisation, which MicroOS replaces with its own wizard. `NetworkManager-wait-online` kept boot "unfinished". `ldconfig`, journal catalog and `systemd-update-done` ran on the first boot (~40 s emulated). `systemd-binfmt` registered Python `.pyc` files as executables. |
| Storage | Compilers + kernel headers (~190 MB), `rpi-eeprom` (Pi 4/5 only), `rpi-connect-lite` (remote access service), `mkvtoolnix`, Python type stubs: never used. Image shipped with **no free space** (system broke if the first-boot resize did not run); the 1 GiB swap file could fill a card that was not expanded yet. |
| SD-card wear | Journal stored on the card; `/tmp` on the card. |
| RAM / CPU | `cron` and `mpris-proxy` running without a purpose. The interface imported numpy and pkg_resources through pygame (~65 % of its import time, several MB of RAM). Translucent-shape cache allowed 24 MB. |
| Responsiveness | Background results (Wi-Fi scan, downloads) waited for the next input timeout: `wake()` did not interrupt the input wait on the device. |

## 2. Changes (all reversible)

System level - applied at build time by `mos-optimize apply --offline`, which also records the
original state, so `sudo /usr/lib/microos/bin/mos-optimize rollback` restores it on the Pi:

* services off: NetworkManager-wait-online, cron, console-setup, keyboard-setup, apparmor, e2scrub,
  dpkg-db-backup, apt-daily, man-db, ModemManager, triggerhappy, rpi-eeprom-update; user service mpris-proxy
* cloud-init disabled (`/etc/cloud/cloud-init.disabled`), systemd-binfmt masked
* journal in RAM (16 MB), `/tmp` in RAM (tmpfs, max 64 MB), dirty write-back every 15 s
* `sudo mos-optimize status` shows the state of every item

Image build (`build/configure_microos.sh`):
* unused packages purged - only if apt would not also remove a protected package
  (Python, pygame, network, Bluetooth, audio, camera, ffmpeg, Chromium, kernel, firmware...)
* first-boot housekeeping (ldconfig, journal catalog, `/etc/.updated`) done at build time
* 600 MB free space kept in the image; swap file fixed at 512 MiB (+ compressed RAM swap)

Interface:
* numpy / pkg_resources not loaded with pygame (still importable by apps that need them)
* self-pipe wake-up for the input loop; translucent cache 8 MB; frame pacing, pointer fast path,
  one-copy framebuffer writes (1.0.1–1.0.3)

Kept on purpose: avahi (microos.local), Bluetooth, NetworkManager + wpa_supplicant (one process,
used by NetworkManager), serial console (headless recovery), fstrim timer (good for SD cards),
ext4 default commit interval (5 s - safer on power loss than longer intervals).

## 3. Measurements

QEMU `raspi3b` limited to 512 MB (`mem=512M`), same machine, run back to back with
`tests/qemu/bench.sh`. **Emulated** - absolute times are several times slower than a real
Pi Zero 2 W; use them to compare versions. Normal (second) boot:

| | 1.0.4 | 1.0.5 |
|---|---|---|
| MicroOS service started | 112.3 s | 88.7 s (−21 %) |
| interface process started | 121.1 s | 96.8 s (−20 %) |
| boot finished (systemd) | not finished after 3 min (wait-online) | 89.1 s |
| RAM used, whole system (idle) | 135 MB | 130 MB |
| MicroOS interface RSS | 44.9 MB | 38.3 MB (−15 %) |
| root filesystem used | 2.9 GB | 2.0 GB (−0.9 GB) |
| running services | 11 | 10 |
| idle CPU (10 s sample) | 0.5 % | 0.3 % |
| SD-card writes in the first ~2.5 min | 7.7 MB | 7.3 MB |
| failed units | 0 | 0 |

On the host: interface imports 200 ms → 65 ms; `wake()` → input loop 5 s → 0.2 s; memory flat
over 348 app launches (Python objects +0.05 MB).

Not measured: CPU temperature (the emulator has no sensor) and real-hardware timings. Every boot
of 1.0.5 writes `microos-report.txt` to the SD card's `bootfs` drive with these numbers measured on
the real Pi (plus `vcgencmd measure_temp` and throttling state).

## 4. Tools

* `mos-report` - system report (`sudo /usr/lib/microos/bin/mos-report --print`), automatic 90 s after boot
* `mos-optimize apply | rollback | status`
* `tests/qemu/bench.sh IMAGE LABEL` - emulator benchmark (two boots, reports in `tests/qemu/results`)
* `tests/audit_ui.py` - taps every element of every screen; crashes, covered buttons, keyboard problems
* `tests/test_leaks.py` - long-run memory check
