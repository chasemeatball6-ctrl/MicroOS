## MicroOS 1.0 for Raspberry Pi Zero 2 W

**Download `MicroOS-1.0.0.img.xz` below** (about 480 MB, one file, no joining needed).

### Put it on an SD card
1. Install **Raspberry Pi Imager** from raspberrypi.com/software
2. Choose Device → **Raspberry Pi Zero 2 W**
3. Choose OS → **Use custom** → pick `MicroOS-1.0.0.img.xz` (no need to unzip)
4. Choose Storage → your SD card (8 GB or bigger) → Next → **No** to OS customisation
5. Put the card in the Pi, plug in the screen, then power. Wait 1–2 minutes for the setup wizard.

Check the download (optional): compare with `MicroOS-1.0.0.img.xz.sha256`.

### Honest status
- Passed 79/79 automated image checks and boots in the QEMU emulator.
- **Not yet tested on a real Raspberry Pi.** Please report what you see.
- On a 1080p monitor, Settings → Display → Screen resolution → 1280x720 is smoother.
