# Flashing MicroOS with Raspberry Pi Imager

You need: a microSD card of **8 GB or larger** (Class 10 / A1 recommended), a card reader, and
`MicroOS-1.0.0.img.xz` (or `MicroOS.img.xz`).

## 1. Check the download (optional, recommended)

Compare the SHA-256 checksum with `MicroOS-1.0.0.img.xz.sha256`:

* Linux / macOS: `sha256sum MicroOS-1.0.0.img.xz` (macOS: `shasum -a 256 …`)
* Windows (PowerShell): `Get-FileHash MicroOS-1.0.0.img.xz -Algorithm SHA256`

## 2. Write the card

1. Install Raspberry Pi Imager from raspberrypi.com/software and start it.
2. **Choose Device** → *Raspberry Pi Zero 2 W*.
3. **Choose OS** → scroll to the bottom → **Use custom** → select `MicroOS-1.0.0.img.xz`
   (no need to decompress it).
4. **Choose Storage** → your microSD card. Double-check: everything on it will be erased.
5. **Next**. Imager asks whether to apply OS customisation settings:
   * **No** is fine — MicroOS has its own setup wizard.
   * **Edit settings** works too, but only these options matter: *wireless LAN* (SSID, password,
     country) and *Services → Enable SSH*. Leave hostname/username alone: MicroOS uses the user
     `mos` and sets the device name in its wizard. (Imager may still create the extra user you
     enter; it is harmless.)
6. Confirm, wait for writing **and verifying** to finish, then eject the card.

Other tools (balenaEtcher, `dd`, Win32 Disk Imager with the decompressed `.img`) work as well.

## 3. Optional: Wi-Fi without a screen or keyboard

After writing, the card's small **boot partition** (FAT, readable on any computer, label
`MICROOS` or `bootfs`) contains `microos-wifi.txt.example`. Copy it to `microos-wifi.txt` and fill in:

```
SSID=MyNetwork
PASSWORD=my-wifi-password
COUNTRY=GB
```

MicroOS imports it on the next boot and deletes the file afterwards. The Pi Zero 2 W only supports
2.4 GHz Wi-Fi.

## 4. First start

1. Insert the card into the Pi Zero 2 W.
2. Connect the display (mini-HDMI adapter, or an SPI/DSI touchscreen — SPI panels need one line in
   `config.txt`, see [docs/hardware.md](../docs/hardware.md)).
3. Connect USB devices through a micro-USB **OTG** adapter/hub on the port marked **USB**
   (not PWR IN): webcam, mouse, keyboard.
4. Connect a good 5 V / 2.5 A supply to **PWR IN**.

The first boot takes longer (about 1–2 minutes): the filesystem is expanded to fill the card and
the system reboots once automatically. Then the MicroOS boot animation and the setup wizard appear.
Later boots go straight to the lock screen.

## Raspberry Pi Imager repository entry

The build also writes `out/os_list_microos.json`. Host the `.img.xz` and that JSON on a web server,
replace the `url` field, and start Imager with `rpi-imager --repo https://…/os_list_microos.json`
to get MicroOS listed in the OS menu.
