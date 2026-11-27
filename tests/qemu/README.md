# Full-system boot test in QEMU

Boots a built MicroOS image on QEMU's `raspi3b` machine (BCM2837) and screenshots the framebuffer.

```bash
sudo apt-get install qemu-system-arm mtools
tests/qemu/boot_qemu.sh out/MicroOS.img      # extracts kernel/dtb, makes a 4 GB test copy, boots
```

Notes / limits (see docs/testing.md):
* The Pi 3 device tree + 64-bit kernel from the image are used; QEMU does not run the GPU firmware.
* `systemd.watchdog_sec=off` is required: QEMU resets immediately when the watchdog is armed.
* The initramfs is skipped (it waits for hardware QEMU does not emulate).
* QEMU's USB emulation did not deliver keyboard/tablet input to the guest in our runs.
