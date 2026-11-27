# Shutdown, restart and power

## Power menu

Open it from **quick settings → Power**, a short press of the GPIO power button, or F12 in the
simulator. Options: **Shut down**, **Restart** (both ask for confirmation), **Screen off**, **Lock**,
**Safe mode**, **Recovery**.

* **Shut down** shows the *Shutting down* screen, saves settings, and asks systemd to power off.
  Wait until the screen goes dark and the Pi's green LED stops flashing (≈10 s) before removing power.
* **Restart** shows the *Restarting* screen and reboots.

## Turning it on again

* **Power switch / cable** (option A): just switch power on.
* **GPIO3 button** (option B): press it while the Pi is halted but still powered.
* A Pi with no power at all can only be started by applying power — software cannot do it.

Wiring and the latching-circuit option are in [hardware.md](hardware.md#power-button-and-power-switching).

## Screen timeout, sleep and brightness

* Screen timeout: 15 s … 30 min or never (quick settings tile, Settings → Display / Power). Five
  seconds before the timeout the screen dims; then it turns off (framebuffer blank / backlight off)
  and the device locks. Any touch, click or key wakes it (that first input is not passed to apps).
* Alternatively choose *Show clock screensaver* (a dim clock that moves every minute).
* The Pi has no low-power sleep state that can be woken by touch; "sleep" in MicroOS means
  screen off + CPU governor `powersave`.
* Brightness: real backlight control where the panel exposes `/sys/class/backlight`; otherwise
  MicroOS dims the picture in software (closest practical alternative; HDMI has no backlight API).

## Power saving and low memory

* **Power saving** (quick settings tile): 20 fps animation cap, `powersave` CPU governor, keep
  animations minimal.
* **Low-memory mode** (automatic below 60 MB available, or forced on): background apps are closed,
  caches cleared, only one background app kept.

## Unexpected power loss

MicroOS is designed to survive pulling the plug: atomic settings writes, SQLite WAL database,
ext4 journaling with automatic repair at boot, and update packages that are only switched in after
complete verification. You may still lose the last few seconds of unsaved edits.
