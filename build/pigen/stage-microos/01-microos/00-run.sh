#!/bin/bash -e
# Copy MicroOS into the image being built by pi-gen.
SRC="${MICROOS_SRC:?set MICROOS_SRC to the MicroOS repository}"
source "$SRC/build/config.env"
rsync -a --chown=root:root "$SRC/rootfs/" "${ROOTFS_DIR}/"
chmod 440 "${ROOTFS_DIR}/etc/sudoers.d/microos"
APP="${ROOTFS_DIR}/usr/lib/microos/versions/${MOS_VERSION}"
mkdir -p "$APP"
rsync -a --exclude __pycache__ "$SRC/microos" "$SRC/assets" "$SRC/wallpapers" "$SRC/store_apps" "$APP/"
ln -sfn "versions/${MOS_VERSION}" "${ROOTFS_DIR}/usr/lib/microos/current"
"$SRC/build/make_keys.sh"
install -D -m 644 "$SRC/build/keys/microos-update-public.pem" "${ROOTFS_DIR}/usr/lib/microos/keys/update-public.pem"
install -m 755 "$SRC/build/configure_microos.sh" "${ROOTFS_DIR}/tmp/configure_microos.sh"
# boot partition files (pi-gen mounts it at /boot/firmware)
cat "$SRC/boot/config-microos.txt" >> "${ROOTFS_DIR}/boot/firmware/config.txt"
cp "$SRC/boot/MICROOS-README.txt" "$SRC/boot/microos-wifi.txt.example" "${ROOTFS_DIR}/boot/firmware/"
sed -i 's/console=tty1/console=tty3/; s/$/ quiet loglevel=3 logo.nologo vt.global_cursor_default=0 consoleblank=0/' \
    "${ROOTFS_DIR}/boot/firmware/cmdline.txt"
on_chroot << CHEOF
PACKAGES="" MOS_VERSION="${MOS_VERSION}" bash /tmp/configure_microos.sh
rm -f /tmp/configure_microos.sh
CHEOF
