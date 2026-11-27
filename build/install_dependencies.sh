#!/bin/bash
# Install the tools needed to BUILD the MicroOS image on a Debian/Ubuntu x86_64
# or arm64 computer (or WSL2). The Raspberry Pi itself needs nothing extra.
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then echo "Run as root: sudo $0"; exit 1; fi
apt-get update
apt-get install -y --no-install-recommends \
    curl ca-certificates xz-utils fdisk e2fsprogs mtools dosfstools zerofree rsync \
    qemu-user-static binfmt-support openssl python3 python3-pygame
# 32-bit ARM emulation for the chroot (skipped automatically on ARM build hosts)
if [ "$(uname -m)" != "armv7l" ] && [ "$(uname -m)" != "aarch64" ]; then
    systemctl restart systemd-binfmt 2>/dev/null || update-binfmts --enable qemu-arm 2>/dev/null || true
fi
echo "Build dependencies installed."
