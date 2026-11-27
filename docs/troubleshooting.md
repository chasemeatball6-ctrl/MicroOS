# Troubleshooting

## Nothing on the screen

| Symptom | Try |
|---|---|
| Black HDMI screen, green LED blinking | Wait 2 minutes on the very first boot (filesystem expansion + reboot). Try another HDMI cable/adapter; plug HDMI in *before* power |
| Black screen on an SPI panel | Uncomment the matching `dtoverlay=` line in `config.txt` (MicroOS section) on the boot partition |
| Picture cut off / wrong size on small HDMI panels | Add `video=HDMI-A-1:800x480M@60` (your panel's resolution) to the single line in `cmdline.txt` |
| Text console instead of MicroOS | The interface failed repeatedly; it switches to recovery automatically. Or create `microos-recovery` on the boot partition |
| Green LED does not blink at all | Card not written correctly or not inserted fully; re-flash and verify in Imager |

## Touch and input

| Symptom | Try |
|---|---|
| Touch is offset | Settings → Touchscreen → Calibrate |
| Touch moves the wrong way | Settings → Touchscreen: Swap X/Y, Invert X/Y, then calibrate |
| Touch wrong only after rotating | keep *Rotate touch input with the screen* on, then recalibrate |
| Touch does nothing | Recovery → Touch, mouse & keyboard: is a "touch" device listed? Check the SPI overlay |
| No mouse pointer | Use a data-capable OTG adapter on the port marked **USB**; move the mouse (the pointer hides after touch) |
| On-screen keyboard covers the field | Use the ⌄ key on the keyboard to hide it, or a USB keyboard |

## Wi-Fi / Bluetooth / network

| Symptom | Try |
|---|---|
| No networks found | The Zero 2 W only sees **2.4 GHz** networks. Set the time zone (also sets Wi-Fi country) |
| Wrong password | Wi-Fi → tap the network → *Forget*, then connect again |
| Weather / Browser / Downloads fail | They need internet — check Recovery → Network diagnostics |
| Bluetooth device does not pair | Devices that need a PIN: `bluetoothctl` in Terminal |
| Can't reach the Pi by name | Use the IP shown in Settings → Network; `microos.local` needs mDNS on your computer |

## Camera

See [camera.md](camera.md#troubleshooting). Most problems are power (use a powered hub) or a
charge-only OTG cable.

## Performance

* Large HDMI modes (1080p) are slow to redraw on the Zero 2 W — use 1280×720 or less.
* Turn on **Power saving** or turn off animations (Settings → Appearance → Animations).
* System Monitor shows memory and *Power / throttling*: "Under-voltage" means a better power supply is needed.
* MicroOS closes background apps automatically when memory runs low.

## Interface problems

* An app keeps crashing: App Manager → app → *Crash information*; then *Force stop* / *Restart*.
* Settings in a bad state: Power menu → **Safe mode**, or Recovery → *Reset interface settings*.
* After an update something is wrong: Update Center → *Roll back*.
* Logs: Recovery → System logs, or over SSH `journalctl -u microos -b`.

## Forgotten PIN

Create an empty `microos-recovery` file on the boot partition, boot into recovery mode and choose
*Reset interface settings*… note this does **not** clear the PIN. To clear only the PIN, enable SSH
(create a file `ssh` on the boot partition) and run:

```bash
python3 -c "import json;p='/home/mos/.config/microos/settings.json';d=json.load(open(p));d['lock.pin']='';json.dump(d,open(p,'w'))"
```

or use Recovery → *Reset all MicroOS settings* (files are kept).
