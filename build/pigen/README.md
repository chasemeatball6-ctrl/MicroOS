# Building MicroOS with pi-gen (alternative, UNTESTED)

The shipped image is produced by `build/build_microos.sh`, which customises the pinned official
Raspberry Pi OS Lite image. This folder offers the same customisation as a **pi-gen** stage for
people who want to build the whole OS from scratch. It has **not** been run by the MicroOS build
process; treat it as a starting point.

```bash
git clone --depth 1 https://github.com/RPi-Distro/pi-gen.git
cp -r /path/to/MicroOS/build/pigen/stage-microos pi-gen/
cp /path/to/MicroOS/build/pigen/config pi-gen/config
MICROOS_SRC=/path/to/MicroOS ./pi-gen/build-docker.sh    # or: sudo ./build.sh
```

The stage reuses `build/configure_microos.sh`, `rootfs/` and `boot/` from this repository, so both
build paths stay in sync.
