# First boot and the setup wizard

## What happens on the very first power-on

1. Raspberry Pi firmware starts (the rainbow screen is disabled).
2. Raspberry Pi OS expands the root filesystem to the whole card and reboots once (≈30–60 s,
   text may briefly appear).
3. The MicroOS boot animation: MOS logo, **MICROOS**, *A SMALL OS. A BIG EXPERIENCE.*,
   **MOS SYSTEM INITIALIZING** and a loading bar while MicroOS detects the display, touch and
   USB input devices, USB devices and cameras, and starts its services.
4. The **setup wizard** (first boot only).

From the second boot on, step 2 is skipped and a pre-rendered MicroOS splash is shown by the
`microos-splash` service as soon as the framebuffer exists, before Python starts.

## Wizard pages

| # | Page | Notes |
|---|---|---|
| 1 | Welcome to MicroOS | works with touch, mouse or keyboard |
| 2 | Language | MOS 1.0 interface text is English; choice is stored |
| 3 | Time zone | searchable list; also sets the Wi-Fi regulatory country |
| 4 | Wi-Fi | scan, tap a network, enter password; *Skip* is fine |
| 5 | Device name | becomes the hostname (`name.local` on your network) |
| 6 | Screen orientation | 0 / 90 / 180 / 270° — the layout reorganises immediately |
| 7 | Touchscreen | detection result + a tap target to check alignment, *Calibrate now* |
| 8 | USB camera | lists detected UVC webcams; plug one in any time later |
| 9 | Look | dark / light theme, accent colour |
| 10 | Device PIN | optional, 4+ digits, stored as a salted hash |
| 11 | Finish | summary → *Start using MicroOS* |

Everything is saved immediately in `/home/mos/.config/microos/settings.json`. Run the wizard again
any time: **Settings → System → Run setup wizard again**.

## After setup

* **Unlock**: swipe up (touch), click or press Enter. With a PIN, enter it on the PIN pad or keyboard.
* **Home**: swipe left/right for pages, swipe up (or tap the ⋮⋮⋮ dock button) for all apps,
  pull down from the top for notifications and quick settings.
* **Navigation**: ◁ back · ○ home · ▢ recent apps (or gesture navigation in Settings → Appearance).
* Default SSH/terminal account: `mos` / `microos` — change it in **Settings → Security**.
