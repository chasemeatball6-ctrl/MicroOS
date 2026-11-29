#!/bin/bash
# Runs INSIDE the image (ARM chroot) during the build. Installs packages,
# creates the "mos" user, enables MicroOS services and trims the system.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8
log() { echo "[MicroOS chroot] $*"; }

# Keep kernel / firmware / bootloader packages exactly as in the base image:
# the boot partition is not mounted in the chroot, so they must not change.
apt-mark hold raspi-firmware linux-image-rpi-v6 linux-image-rpi-v7 linux-image-rpi-v7l linux-image-rpi-v8 \
    linux-image-rpi-2712 initramfs-tools rpi-eeprom >/dev/null 2>&1 || true

log "apt update"
apt-get update -o Acquire::Retries=3
log "installing: $PACKAGES"
# shellcheck disable=SC2086
apt-get install -y --no-install-recommends -o Acquire::Retries=3 $PACKAGES
if apt-cache show pi-bluetooth >/dev/null 2>&1; then
    apt-get install -y --no-install-recommends pi-bluetooth || true
fi
apt-mark unhold raspi-firmware linux-image-rpi-v6 linux-image-rpi-v7 linux-image-rpi-v7l linux-image-rpi-v8 \
    linux-image-rpi-2712 initramfs-tools rpi-eeprom >/dev/null 2>&1 || true
apt-get clean
rm -rf /var/lib/apt/lists/*_Packages /var/lib/apt/lists/*_Translation-* /var/cache/apt/*.bin

log "creating user mos"
if id pi >/dev/null 2>&1; then
    userdel -r pi 2>/dev/null || userdel pi || true
fi
if ! id mos >/dev/null 2>&1; then
    useradd -m -u 1000 -U -s /bin/bash -c "MicroOS" mos
fi
echo "mos:microos" | chpasswd
for g in video input render audio plugdev netdev bluetooth systemd-journal gpio i2c spi dialout users; do
    getent group "$g" >/dev/null && usermod -aG "$g" mos
done
for d in Downloads Pictures Pictures/Camera Pictures/Screenshots Pictures/Wallpapers Videos Music Documents Backups \
         .config/microos .local/share/microos .cache/microos; do
    install -d -o mos -g mos "/home/mos/$d"
done
install -d -o mos -g mos -m 755 /var/lib/microos
install -d -m 755 /media/mos

log "first-boot user wizard off, MicroOS services on"
systemctl disable userconfig.service >/dev/null 2>&1 || true
systemctl mask userconfig.service >/dev/null 2>&1 || true
# systemd's own first-boot prompts (locale/keymap/timezone/root password) would wait on the
# console before MicroOS starts; MicroOS asks these questions in its own wizard instead.
systemctl mask systemd-firstboot.service >/dev/null 2>&1 || true
rm -f /etc/systemd/system/getty@tty1.service.d/autologin.conf
systemctl enable microos.service microos-bootcfg.service microos-splash.service microos-shutdown-splash.service
systemctl set-default multi-user.target
systemctl disable ssh >/dev/null 2>&1 || true          # enable from Settings or with an "ssh" file on the boot partition
# services MicroOS does not need (less boot time, RAM and SD-card writes):
#  console-setup / keyboard-setup: text-console font+keymap (MicroOS draws its own UI; the
#  recovery console keeps the kernel's default US layout), apparmor: no profiles are used,
#  e2scrub / dpkg-db-backup: periodic disk checks and package database backups
for s in rpi-eeprom-update.service apt-daily.timer apt-daily-upgrade.timer man-db.timer ModemManager.service \
         triggerhappy.service triggerhappy.socket dphys-swapfile.service \
         console-setup.service keyboard-setup.service apparmor.service e2scrub_reap.service e2scrub_all.timer \
         dpkg-db-backup.timer; do
    systemctl disable "$s" >/dev/null 2>&1 || true
done

log "identity"
echo microos > /etc/hostname
if grep -q "^127.0.1.1" /etc/hosts; then
    sed -i 's/^127\.0\.1\.1.*/127.0.1.1\tmicroos/' /etc/hosts
else
    echo -e "127.0.1.1\tmicroos" >> /etc/hosts
fi
cat > /etc/issue <<'EOF'
MicroOS (MOS) - \n \l

EOF
cat > /etc/motd <<'EOF'

  MicroOS (MOS) maintenance shell.
  Recovery menu: sudo /usr/lib/microos/bin/mos-recovery-tui

EOF

log "trimming files the Pi Zero 2 W never uses"
# kernel modules for the original Pi Zero / Pi 1 (ARMv6) - the Zero 2 W boots kernel7 (or kernel8)
rm -rf /lib/modules/*-rpi-v6
# firmware for PCIe / PC Wi-Fi chips that cannot be attached to a Zero 2 W
# (kept: brcm/cypress for the onboard radio, raspberrypi, and USB dongle firmware)
for d in ath10k ath11k ath12k rtw89 mediatek mrvl qcom amdgpu radeon nvidia i915 intel netronome mellanox; do
    rm -rf "/usr/lib/firmware/$d"
done
# translations, manuals and documentation (copyright files are kept)
find /usr/share/locale -mindepth 1 -maxdepth 1 -type d ! -name 'en*' ! -name 'locale.alias' -exec rm -rf {} +
rm -rf /usr/share/man/* /usr/share/info/* /usr/share/lintian/*
find /usr/share/doc -type f ! -name 'copyright' -delete
find /usr/share/doc -type d -empty -delete
cat > /etc/dpkg/dpkg.cfg.d/01-microos-slim <<'EOF2'
# MicroOS: keep the image small - no manuals, docs or translations from future package installs
path-exclude /usr/share/man/*
path-exclude /usr/share/info/*
path-exclude /usr/share/doc/*
path-include /usr/share/doc/*/copyright
path-exclude /usr/share/locale/*
path-include /usr/share/locale/en*
path-include /usr/share/locale/locale.alias
EOF2

log "precompiling Python bytecode"
python3 -m compileall -q -j 0 /usr/lib/microos/versions >/dev/null || python3 -m compileall -q /usr/lib/microos/versions >/dev/null

log "sanity checks"
python3 -c "import pygame, evdev, sqlite3; print('pygame', pygame.version.ver, '| SDL', pygame.get_sdl_version())"
PYTHONPATH=/usr/lib/microos/current python3 -c "import microos, microos.launcher.shell; print('MicroOS', microos.VERSION, 'imports OK')"
visudo -c -f /etc/sudoers.d/microos
command -v ffmpeg zbarimg qrencode v4l2-ctl nmcli bluetoothctl amixer >/dev/null
log "done"
