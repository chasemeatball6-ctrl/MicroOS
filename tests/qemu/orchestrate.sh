#!/bin/bash
# Boot test.img, wait for MicroOS on screen, drive input, collect screenshots.
cd "$(dirname "$0")"
rm -f qmp.sock serial.log o*.ppm o*.png
qemu-system-aarch64 -M raspi3b -m 1G -smp 4 -kernel kernel8.img -dtb bcm2710-rpi-3-b.dtb \
  -drive file=test.img,if=sd,format=raw \
  -append "earlycon=pl011,0x3f201000 console=ttyAMA0,115200 root=/dev/mmcblk0p2 rootfstype=ext4 rootwait fsck.repair=yes loglevel=4 systemd.watchdog_sec=off vt.global_cursor_default=0 dwc_otg.fiq_fsm_enable=0" \
  -usb -device usb-kbd -device usb-tablet -serial file:serial.log -display none -qmp unix:qmp.sock,server,nowait -no-reboot &
QPID=$!
start=$(date +%s)
nonblack() { python3 - "$1" <<'PY'
import sys, pygame
s = pygame.image.load(sys.argv[1]); w, h = s.get_size()
print(1 if any(sum(s.get_at((x, y))[:3]) > 60 for x in range(0, w, 37) for y in range(0, h, 29)) else 0)
PY
}
n=0
while kill -0 $QPID 2>/dev/null; do
  sleep 20; n=$((n+1))
  python3 qmp.py qmp.sock shot $PWD/o_wait.ppm >/dev/null 2>&1
  if [ "$(nonblack o_wait.ppm 2>/dev/null | tail -1)" = 1 ]; then echo "UI visible after $(( $(date +%s) - start )) s"; break; fi
  [ $n -gt 45 ] && { echo "UI never appeared"; break; }
done
sleep 20
python3 qin.py shot:$PWD/o1.ppm key:tab wait:3 shot:$PWD/o2.ppm key:ret wait:8 shot:$PWD/o3.ppm click:16384,16384 wait:4 click:29000,29500 wait:8 shot:$PWD/o4.ppm
echo "boot+input done after $(( $(date +%s) - start )) s"
python3 qmp.py qmp.sock quit >/dev/null 2>&1; sleep 3; kill $QPID 2>/dev/null
python3 -c "
import pygame
for n in ['o_wait','o1','o2','o3','o4']:
    try: pygame.image.save(pygame.image.load(n+'.ppm'), n+'.png')
    except Exception as e: print(e)" 2>&1 | grep -v "pygame \|Hello"
