#!/bin/bash
# Emulator benchmark: boot a MicroOS image twice in QEMU (raspi3b, limited to 512 MB like the
# Pi Zero 2 W) and collect the mos-report output of each boot.
#   tests/qemu/bench.sh IMAGE LABEL
# Results: tests/qemu/results/LABEL-boot1.txt (first boot), LABEL-boot2.txt (normal boot),
#          LABEL-serial*.log. Numbers are from EMULATION (TCG on a PC) - useful to compare
#          before/after, not equal to real Pi Zero 2 W timings.
# If the image has no mos-report yet (older versions), it is added to the copy only.
set -euo pipefail
IMG="$(realpath "${1:?image}")"; LABEL="${2:?label}"
D="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$D/../.." && pwd)"
W="$D/work-$LABEL"; R="$D/results"; mkdir -p "$W" "$R"
export MTOOLS_SKIP_CHECK=1
cp --sparse=always "$IMG" "$W/disk.img"
truncate -s 4G "$W/disk.img"
# like the first boot on a Pi (resize in the initramfs, which QEMU boots without): grow the
# root partition and filesystem to fill the (virtual 4 GB) card
echo ", +" | sfdisk --no-reread --quiet -N 2 "$W/disk.img" >/dev/null
pj=$(sfdisk -J "$W/disk.img")
p() { echo "$pj" | python3 -c "import json,sys;print(json.load(sys.stdin)['partitiontable']['partitions'][$1]['$2'])"; }
BOFF=$(( $(p 0 start) * 512 )); ROFF=$(( $(p 1 start) * 512 )); RSIZE=$(( $(p 1 size) * 512 ))
for f in kernel8.img bcm2710-rpi-3-b.dtb; do mcopy -o -i "$W/disk.img@@$BOFF" "::/$f" "$W/"; done
L=$(losetup -f --show -o $ROFF --sizelimit $RSIZE "$W/disk.img")
e2fsck -pf "$L" >/dev/null || true
resize2fs "$L" >/dev/null 2>&1
losetup -d "$L"
M="$W/mnt"; mkdir -p "$M"
mount -o loop,offset=$ROFF,sizelimit=$RSIZE "$W/disk.img" "$M"
if [ ! -x "$M/usr/lib/microos/bin/mos-report" ]; then
    echo "adding mos-report to this copy (image predates it)"
    install -m 755 "$ROOT/rootfs/usr/lib/microos/bin/mos-report" "$M/usr/lib/microos/bin/mos-report"
    install -m 644 "$ROOT/rootfs/etc/systemd/system/microos-report.service" "$ROOT/rootfs/etc/systemd/system/microos-report.timer" "$M/etc/systemd/system/"
    mkdir -p "$M/etc/systemd/system/timers.target.wants"
    ln -sf /etc/systemd/system/microos-report.timer "$M/etc/systemd/system/timers.target.wants/microos-report.timer"
fi
umount "$M"
for n in 1 2; do
    mdel -i "$W/disk.img@@$BOFF" ::/microos-report.txt 2>/dev/null || true
    start=$(date +%s)
    timeout 1500 qemu-system-aarch64 -M raspi3b -m 1G -smp 4 -kernel "$W/kernel8.img" -dtb "$W/bcm2710-rpi-3-b.dtb" \
      -drive file="$W/disk.img",if=sd,format=raw \
      -append "console=ttyAMA0,115200 root=/dev/mmcblk0p2 rootfstype=ext4 rootwait fsck.repair=yes loglevel=4 systemd.watchdog_sec=off dwc_otg.fiq_fsm_enable=0 mem=512M microos.bench=poweroff" \
      -usb -device usb-kbd -device usb-tablet -serial file:"$R/$LABEL-serial$n.log" -display none -no-reboot || true
    echo "boot $n: QEMU ran $(( $(date +%s) - start )) s"
    mtype -i "$W/disk.img@@$BOFF" ::/microos-report.txt > "$R/$LABEL-boot$n.txt" 2>/dev/null || echo "no report (boot $n)" > "$R/$LABEL-boot$n.txt"
    grep -E "reboot: Power down|reboot: Restarting" "$R/$LABEL-serial$n.log" | tail -1 || true
done
rm -rf "$W"
echo "results in $R/$LABEL-boot{1,2}.txt"
