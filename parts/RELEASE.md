## MicroOS 1.0.4 for Raspberry Pi Zero 2 W

**Download `MicroOS-1.0.4.img.xz` below** (one file, no joining needed).

### What's new in 1.0.4
- **Web:** a full web browser (Chromium) with tabs, address bar and Back button. Open **Web** on the dock, type an address or search, press Go.
- **Focus mode:** while the browser is open, MicroOS closes everything else so the web gets the whole Pi. Close the browser window (X, top right) and MicroOS comes back where you were.
- Typing inside the browser needs a USB keyboard; type addresses on the MicroOS Web screen with the on-screen keyboard.

### Also in 1.0.3
- **Smoother animations and scrolling:** frames no longer wait an extra frame after drawing (up to about 2x the frame rate on the Pi).
- Idle screens redraw every 10 s instead of every second: less CPU use and heat, so the Pi slows itself down less.
- No more pauses from Python's memory clean-up during animations.
- The CPU speeds up sooner when you touch or scroll, and runs at full speed for the first 30 s of boot.
- Swap: compressed RAM plus a 1 GB swap file on the SD card for overflow; unneeded boot services switched off.

### Also in 1.0.2
- **Ribbon camera support:** Raspberry Pi camera modules on the camera connector work in Camera and QR Scanner (live preview, full-resolution photos, video). The Zero 2 W needs a *Pi Zero camera cable* (22-pin). Connect it with the Pi turned off.

### Also in 1.0.1
- **Faster on big screens (1920x1080):** each frame goes straight into screen memory, and moving the mouse over the screen only repaints the pointer, so the mouse stays smooth.
- No extra dimming work on HDMI monitors at normal brightness (use your monitor's own brightness buttons).
- Music player with keyboard and mouse control.
- Screen Cast app removed.

### Put it on an SD card
1. Install **Raspberry Pi Imager** from raspberrypi.com/software
2. Choose Device → **Raspberry Pi Zero 2 W**
3. Choose OS → **Use custom** → pick `MicroOS-1.0.4.img.xz` (no need to unzip)
4. Choose Storage → your SD card (8 GB or bigger) → Next → **No** to OS customisation
5. Put the card in the Pi, plug in the screen, then power. Wait 1–2 minutes for the setup wizard.

Check the download (optional): compare with `MicroOS-1.0.4.img.xz.sha256`.

Mouse and keyboard go in the Pi's **middle** micro-USB port (labelled USB), through an **OTG adapter**.

Lower resolution for more speed: on the SD card's `bootfs` drive, add ` video=HDMI-A-1:1280x720M@60` to the end of the single line in `cmdline.txt`.

### Honest status
- Passed the automated image checks and boots in the QEMU emulator.
- Boots to the setup screens on a real Pi Zero 2 W (user report); mouse input on real hardware is not confirmed yet.
- Web browser: hand-off tested in the simulator and Chromium tested in a headless compositor on a PC; not yet on a real Pi.
- Ribbon cameras: tested with stand-in camera tools, not yet with a real camera on a Pi.
- Expected speed at 1920x1080 (estimate, not measured on a Pi): the mouse pointer moves smoothly; full-screen scrolling and animations roughly 15–25 fps. 1280x720 is smoother.
