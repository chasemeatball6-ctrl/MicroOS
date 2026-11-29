#!/bin/bash
# Offline verification of a built MicroOS.img (no Raspberry Pi needed).
#
#  * partition table, filesystems and boot configuration
#  * MicroOS files, permissions, services enabled, user + groups, sudoers
#  * the image's own ARM Python/pygame imports every MicroOS module
#  * the real MicroOS interface boots headless INSIDE the image (ARM
#    emulation) and opens every app without crashing
#  * the privileged helper refuses invalid input
#
# This proves the image is complete and internally consistent. It does NOT
# prove hardware compatibility - see docs/testing.md for what still needs a
# real Raspberry Pi Zero 2 W.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
IMG="${1:-$HERE/work/MicroOS.img}"
MNT="$(mktemp -d)"
REPORT="${MOS_TEST_REPORT:-$ROOT/out/test-report.txt}"
export MTOOLS_SKIP_CHECK=1
PASS=0; FAIL=0; LOOP=""
mkdir -p "$(dirname "$REPORT")"
: > "$REPORT"

say() { echo "$*" | tee -a "$REPORT"; }
check() {  # check "description" command...
    local d="$1"; shift
    if "$@" >/dev/null 2>&1; then say "PASS  $d"; PASS=$((PASS+1)); else say "FAIL  $d"; FAIL=$((FAIL+1)); fi
}
cleanup() {
    set +e
    for m in "$MNT/dev/pts" "$MNT/dev" "$MNT/proc" "$MNT/sys" "$MNT/tmp" "$MNT/run" "$MNT"; do
        mountpoint -q "$m" && umount -l "$m"
    done
    [ -n "$LOOP" ] && losetup -d "$LOOP"
    rmdir "$MNT" 2>/dev/null
}
trap cleanup EXIT
[ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 1; }
[ -f "$IMG" ] || { echo "image not found: $IMG"; exit 1; }

say "MicroOS image test - $(date -u +%Y-%m-%dT%H:%MZ)"
say "Image: $IMG ($(du -h "$IMG" | cut -f1))"
say ""
say "== Partitions and boot partition"
pj=$(sfdisk -J "$IMG")
p() { echo "$pj" | python3 -c "import json,sys; print(json.load(sys.stdin)['partitiontable']['partitions'][$1]['$2'])"; }
check "MBR with 2 partitions" test "$(echo "$pj" | python3 -c "import json,sys;print(len(json.load(sys.stdin)['partitiontable']['partitions']))")" = 2
check "partition 1 is FAT (type c)" test "$(p 0 type)" = c
check "partition 2 is Linux (type 83)" test "$(p 1 type)" = 83
B="$IMG@@$(( $(p 0 start) * 512 ))"
check "boot: kernel7.img present (Zero 2 W 32-bit kernel)" mdir -i "$B" ::/kernel7.img
check "boot: Zero 2 W device tree present" mdir -i "$B" ::/bcm2710-rpi-zero-2-w.dtb
check "boot: initramfs7 present" mdir -i "$B" ::/initramfs7
check "boot: 64-bit kernel8.img kept" mdir -i "$B" ::/kernel8.img
CMD=$(mtype -i "$B" ::/cmdline.txt)
CFG=$(mtype -i "$B" ::/config.txt)
check "cmdline: single line" test "$(echo "$CMD" | grep -c .)" = 1
check "cmdline: root by PARTUUID" grep -q "root=PARTUUID=" <<<"$CMD"
check "cmdline: console moved off tty1" grep -q "console=tty3" <<<"$CMD"
check "cmdline: quiet boot" grep -q "quiet" <<<"$CMD"
check "cmdline: fsck.repair=yes (power-loss recovery)" grep -q "fsck.repair=yes" <<<"$CMD"
check "config: KMS display driver" grep -q "^dtoverlay=vc4-kms-v3d" <<<"$CFG"
check "config: MicroOS section" grep -q "MicroOS (MOS)" <<<"$CFG"
check "config: rainbow splash disabled" grep -q "^disable_splash=1" <<<"$CFG"
check "config: initial_turbo for faster boot" grep -q "^initial_turbo=30" <<<"$CFG"
check "boot: MICROOS-README.txt" mdir -i "$B" ::/MICROOS-README.txt
check "boot: Wi-Fi example file" mdir -i "$B" ::/microos-wifi.txt.example
say "cmdline.txt: $CMD"

say ""
say "== Root filesystem"
LOOP=$(losetup -f --show -r -o $(( $(p 1 start) * 512 )) --sizelimit $(( $(p 1 size) * 512 )) "$IMG")
check "ext4 filesystem is clean (e2fsck -n)" e2fsck -fn "$LOOP"
mount -o ro "$LOOP" "$MNT"
R="$MNT"
check "base system is Raspberry Pi OS / Debian 13 trixie" grep -q "trixie" "$R/etc/os-release"
check "armhf userland" test -f "$R/usr/lib/arm-linux-gnueabihf/libc.so.6"
check "/etc/microos-release" grep -q 'NAME="MicroOS"' "$R/etc/microos-release"
check "current -> versions symlink" test -L "$R/usr/lib/microos/current"
check "application layer present" test -f "$R/usr/lib/microos/current/microos/__init__.py"
check "swap: zram + SD-card file configured" grep -q "^Mechanism=zram+file" "$R/etc/rpi/swap.conf.d/50-microos.conf"
check "swap: zram-friendly vm settings" grep -q "vm.swappiness = 100" "$R/etc/sysctl.d/98-microos-swap.conf"
check "optimisation applied (wait-online, cron off; journal + /tmp in RAM)" test ! -e "$R/etc/systemd/system/network-online.target.wants/NetworkManager-wait-online.service" -a ! -e "$R/etc/systemd/system/multi-user.target.wants/cron.service" -a -f "$R/etc/systemd/journald.conf.d/90-microos-optimize.conf" -a -f "$R/etc/systemd/system/tmp.mount.d/90-microos-optimize.conf"
check "cloud-init off, binfmt masked" test -f "$R/etc/cloud/cloud-init.disabled" -a "$(readlink "$R/etc/systemd/system/systemd-binfmt.service")" = /dev/null
check "first-boot housekeeping pre-done (/usr not newer than /etc/.updated)" test -e "$R/etc/.updated" -a ! "$R/usr" -nt "$R/etc/.updated"
check "optimisation backup present (rollback possible)" test -f "$R/var/lib/microos/optimize-backup/units"
check "compilers and kernel headers removed" test ! -e "$R/usr/bin/gcc-14" -a ! -e "$R/usr/bin/arm-linux-gnueabihf-gcc-14"
check "system report tool + timer" test -x "$R/usr/lib/microos/bin/mos-report" -a -L "$R/etc/systemd/system/timers.target.wants/microos-report.timer"
check "unneeded services off (console-setup, keyboard-setup, apparmor)" test ! -e "$R/etc/systemd/system/multi-user.target.wants/console-setup.service" -a ! -e "$R/etc/systemd/system/sysinit.target.wants/keyboard-setup.service" -a ! -e "$R/etc/systemd/system/sysinit.target.wants/apparmor.service"
check "CPU governor tuning in boot config script" grep -q "up_threshold" "$R/usr/lib/microos/bin/mos-bootcfg"
check "web: Chromium and cage installed" test -x "$R/usr/bin/chromium" -a -x "$R/usr/bin/cage"
check "web: mos-web launcher executable" test -x "$R/usr/lib/microos/bin/mos-web"
check "web: mos-session hands over to the browser (exit code 10)" grep -q "rc -eq 10" "$R/usr/lib/microos/bin/mos-session"
check "ribbon camera tools present (rpicam-vid, rpicam-still)" test -x "$R/usr/bin/rpicam-vid" -a -x "$R/usr/bin/rpicam-still"
check "App Store catalog shipped (Sketchpad)" test -f "$R/usr/lib/microos/current/store_apps/sketchpad/manifest.json"
check "bytecode precompiled" test -n "$(find "$R/usr/lib/microos/versions" -name '*.pyc' -print -quit)"
check "update public key installed" test -f "$R/usr/lib/microos/keys/update-public.pem"
check "update private key NOT in image" test -z "$(find "$R" -xdev -name 'microos-update-private.pem' 2>/dev/null)"
for f in mos-session mos-priv mos-splash mos-bootcfg mos-recovery-tui; do
    check "$f executable" test -x "$R/usr/lib/microos/bin/$f"
done
check "mos-priv owned by root and not writable by others" test "$(stat -c '%U %a' "$R/usr/lib/microos/bin/mos-priv")" = "root 755"
check "sudoers rule mode 0440" test "$(stat -c '%a' "$R/etc/sudoers.d/microos")" = 440
check "user mos exists (uid 1000)" grep -q "^mos:x:1000:" "$R/etc/passwd"
check "default pi user removed" bash -c "! grep -q '^pi:' '$R/etc/passwd'"
for g in video input render audio bluetooth netdev; do
    check "mos in group $g" bash -c "grep '^$g:' '$R/etc/group' | grep -qw mos"
done
check "home folders" test -d "$R/home/mos/Pictures/Camera" -a -d "$R/home/mos/Downloads"
for u in microos.service microos-bootcfg.service microos-splash.service microos-shutdown-splash.service; do
    check "unit $u installed" test -f "$R/etc/systemd/system/$u"
done
check "microos.service enabled" test -L "$R/etc/systemd/system/multi-user.target.wants/microos.service"
check "microos-bootcfg enabled" test -L "$R/etc/systemd/system/sysinit.target.wants/microos-bootcfg.service"
check "first-boot user wizard masked" test "$(readlink "$R/etc/systemd/system/userconfig.service")" = /dev/null
check "systemd-firstboot masked (no console prompts)" test "$(readlink "$R/etc/systemd/system/systemd-firstboot.service")" = /dev/null
check "default target multi-user" bash -c "readlink '$R/etc/systemd/system/default.target' | grep -q multi-user"
check "logind: power key handled by MicroOS" grep -q "HandlePowerKey=ignore" "$R/etc/systemd/logind.conf.d/microos.conf"
check "hardware watchdog configured" grep -q "RuntimeWatchdogSec" "$R/etc/systemd/system.conf.d/microos-watchdog.conf"
check "hostname microos" grep -qx microos "$R/etc/hostname"
for b in ffmpeg zbarimg qrencode v4l2-ctl nmcli bluetoothctl amixer python3 sudo openssl; do
    check "command $b" bash -c "ls '$R/usr/bin/$b' '$R/usr/sbin/$b' 2>/dev/null | grep -q ."
done
check "kernel modules for the Zero 2 W kernel (v7) present" bash -c "ls -d '$R'/lib/modules/*-rpi-v7 | grep -q ."
check "onboard Wi-Fi firmware (brcm) kept" test -d "$R/usr/lib/firmware/brcm"
check "DejaVu fonts" test -f "$R/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
check "apt sources restored to official Raspberry Pi servers" bash -c "! grep -rq 'ocf.berkeley' '$R/etc/apt/'"
check "no build proxy left behind" test ! -f "$R/etc/apt/apt.conf.d/00microos-build"
du -sh "$R" 2>/dev/null | sed 's/^/      root filesystem used: /' | tee -a "$REPORT"

say ""
say "== Running the image's own software (ARM emulation)"
mount -t proc proc "$R/proc"; mount -t sysfs sys "$R/sys"
mount --bind /dev "$R/dev"; mount --bind /dev/pts "$R/dev/pts"; mount -t tmpfs tmpfs "$R/tmp"; mount -t tmpfs tmpfs "$R/run"
cp -r "$ROOT/tests" "$R/tmp/tests"
CH="chroot $R /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 HOME=/tmp"
check "sudoers syntax (visudo -c)" $CH visudo -c
check "pygame + evdev import (ARM)" $CH python3 -c "import pygame, evdev"
check "all MicroOS modules import (ARM)" $CH env PYTHONPATH=/usr/lib/microos/current python3 -c "
import pkgutil, importlib, microos
bad = []
for m in pkgutil.walk_packages(microos.__path__, 'microos.'):
    if m.name.endswith('recovery.tui'): continue
    try: importlib.import_module(m.name)
    except Exception as e: bad.append((m.name, e))
assert not bad, bad"
check "mos-priv refuses unknown action" bash -c "! $CH /usr/lib/microos/bin/mos-priv bogus-action"
check "mos-priv refuses bad hostname" bash -c "! $CH /usr/lib/microos/bin/mos-priv set-hostname 'bad;name'"
check "mos-priv refuses non-USB block device" bash -c "! $CH /usr/lib/microos/bin/mos-priv mount mmcblk0p2"
check "mos-priv refuses update outside home" bash -c "! $CH /usr/lib/microos/bin/mos-priv apply-update /etc/passwd"
check "mos-priv refuses unlisted service" bash -c "! $CH /usr/lib/microos/bin/mos-priv service-restart sshd-evil"
say "      headless interface run inside the image (all apps, 480x320) - slow under emulation..."
if $CH env PYTHONPATH=/usr/lib/microos/current:/tmp/tests MOS_SIMULATOR=1 MOS_CAMERA_TEST=1 SDL_VIDEODRIVER=dummy \
      SDL_AUDIODRIVER=dummy MOS_SHOTS=/tmp/shots python3 /tmp/tests/image_smoke.py > "$REPORT.smoke" 2>&1; then
    say "PASS  MicroOS interface boots and opens all apps inside the image"; PASS=$((PASS+1))
else
    say "FAIL  interface smoke test inside the image (see $REPORT.smoke)"; FAIL=$((FAIL+1))
fi
grep -E "^(app|boot|summary)" "$REPORT.smoke" | sed 's/^/      /' | tee -a "$REPORT"
mkdir -p "$ROOT/out/image-shots" && cp "$R"/tmp/shots/*.png "$ROOT/out/image-shots/" 2>/dev/null

say ""
say "== Result: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
