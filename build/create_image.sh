#!/bin/bash
# Create MicroOS.img from the pinned Raspberry Pi OS Lite (armhf) image.
#
#   1. download + verify the base image (cached)
#   2. grow the root filesystem for the build
#   3. copy the MicroOS system overlay and application layer into it
#   4. configure it inside an ARM chroot (qemu-user) with configure_microos.sh
#   5. edit the FAT boot partition with mtools (no kernel vfat support needed)
#   6. shrink the root filesystem again and truncate the image
#
# Needs root (loop devices, chroot). Run build_microos.sh for the full pipeline.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
# shellcheck source=config.env
source "$HERE/config.env"
CACHE="${MOS_CACHE:-$HERE/cache}"
WORK="${MOS_WORK:-$HERE/work}"
IMG="$WORK/$IMG_NAME.img"
MNT="$WORK/root"
export MTOOLS_SKIP_CHECK=1
LOOP=""

log() { echo -e "\033[1;34m[MicroOS build]\033[0m $*"; }
die() { echo -e "\033[1;31m[MicroOS build] ERROR:\033[0m $*" >&2; exit 1; }

cleanup() {
    set +e
    for m in "$MNT/dev/pts" "$MNT/dev" "$MNT/proc" "$MNT/sys" "$MNT/run" "$MNT/tmp" "$MNT"; do
        mountpoint -q "$m" && umount -l "$m"
    done
    [ -n "$LOOP" ] && losetup -d "$LOOP" 2>/dev/null
}
trap cleanup EXIT

[ "$(id -u)" -eq 0 ] || die "run as root"
for t in curl xz sfdisk losetup e2fsck resize2fs mcopy mtype chroot rsync python3 openssl; do
    command -v "$t" >/dev/null || die "missing tool: $t (run build/install_dependencies.sh)"
done

ensure_binfmt() {
    case "$(uname -m)" in armv7l|aarch64) return 0 ;; esac
    [ -d /proc/sys/fs/binfmt_misc ] || mkdir -p /proc/sys/fs/binfmt_misc
    [ -f /proc/sys/fs/binfmt_misc/status ] || mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc
    if [ ! -f /proc/sys/fs/binfmt_misc/qemu-arm ]; then
        Q=$(command -v qemu-arm-static) || die "qemu-user-static is not installed"
        echo ":qemu-arm:M::\x7f\x45\x4c\x46\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x02\x00\x28\x00:\xff\xff\xff\xff\xff\xff\xff\x00\xff\xff\xff\xff\xff\xff\xff\xff\xfe\xff\xff\xff:$Q:F" \
            > /proc/sys/fs/binfmt_misc/register
    fi
    grep -q enabled /proc/sys/fs/binfmt_misc/qemu-arm || die "qemu-arm binfmt handler not enabled"
}

part_field() {  # part_field <img> <partno> start|size
    sfdisk -J "$1" | python3 -c "import json,sys; p=json.load(sys.stdin)['partitiontable']['partitions'][$2-1]; print(p['$3'])"
}

attach_root() {
    local start size
    start=$(part_field "$IMG" 2 start)
    size=$(part_field "$IMG" 2 size)
    LOOP=$(losetup -f --show -o $((start * 512)) --sizelimit $((size * 512)) "$IMG")
}

detach_root() {
    losetup -d "$LOOP"
    LOOP=""
}

# ------------------------------------------------------------------ 1. base image
mkdir -p "$CACHE" "$WORK"
BASE_XZ="$CACHE/$(basename "$BASE_IMAGE_URL")"
if [ ! -f "$BASE_XZ" ]; then
    log "Downloading base image"
    curl -fL --retry 4 -o "$BASE_XZ.part" "$BASE_IMAGE_URL"
    mv "$BASE_XZ.part" "$BASE_XZ"
fi
log "Verifying base image checksum"
echo "$BASE_IMAGE_SHA256  $BASE_XZ" | sha256sum -c - >/dev/null || die "base image checksum mismatch"
log "Decompressing"
xz -dc -T0 "$BASE_XZ" > "$IMG"
ensure_binfmt

# ------------------------------------------------------------------ 2. grow
log "Growing root filesystem by ${GROW_MB} MB for the build"
truncate -s +"${GROW_MB}M" "$IMG"
echo ", +" | sfdisk --no-reread --quiet -N 2 "$IMG" >/dev/null
attach_root
e2fsck -pf "$LOOP" >/dev/null || [ $? -le 1 ]
resize2fs -p "$LOOP" >/dev/null

# ------------------------------------------------------------------ 3. overlay + app layer
mkdir -p "$MNT"
mount "$LOOP" "$MNT"
log "Installing MicroOS system overlay"
rsync -a --chown=root:root "$ROOT/rootfs/" "$MNT/"
chmod 440 "$MNT/etc/sudoers.d/microos"
APP="$MNT/usr/lib/microos/versions/$MOS_VERSION"
log "Installing MicroOS $MOS_VERSION application layer"
mkdir -p "$APP"
rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' "$ROOT/microos" "$APP/"
rsync -a "$ROOT/assets" "$ROOT/wallpapers" "$APP/" 2>/dev/null || true
rsync -a --delete --exclude '__pycache__' "$ROOT/store_apps" "$APP/"     # App Store catalog (offline)
cp "$ROOT/README.md" "$APP/" 2>/dev/null || true
ln -sfn "versions/$MOS_VERSION" "$MNT/usr/lib/microos/current"
"$HERE/make_keys.sh"
install -D -m 644 "$HERE/keys/microos-update-public.pem" "$MNT/usr/lib/microos/keys/update-public.pem"
cat > "$MNT/etc/microos-release" <<EOF
NAME="MicroOS"
SHORT_NAME="MOS"
VERSION="$MOS_VERSION"
VERSION_NAME="MOS ${MOS_VERSION%.*}"
DEVELOPER="MicroOS Team"
BUILD_DATE="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
BASE_IMAGE="$(basename "$BASE_IMAGE_URL")"
TARGET="Raspberry Pi Zero 2 W (armhf)"
EOF

# ------------------------------------------------------------------ 4. chroot configuration
log "Configuring the system inside an ARM chroot (this takes a while under emulation)"
mount -t proc proc "$MNT/proc"
mount -t sysfs sys "$MNT/sys"
mount --bind /dev "$MNT/dev"
mount --bind /dev/pts "$MNT/dev/pts"
mount -t tmpfs tmpfs "$MNT/run"
mount -t tmpfs tmpfs "$MNT/tmp"
cp -L /etc/resolv.conf "$MNT/run/resolv.conf.build" 2>/dev/null || true
cp "$MNT/etc/resolv.conf" "$WORK/resolv.conf.orig" 2>/dev/null || true
rm -f "$MNT/etc/resolv.conf"; cp "$MNT/run/resolv.conf.build" "$MNT/etc/resolv.conf" 2>/dev/null || true

# temporary apt settings for restricted build networks
APT_TMP="$MNT/etc/apt/apt.conf.d/00microos-build"
: > "$APT_TMP"
if [ -n "${MOS_APT_PROXY:-}" ]; then
    printf 'Acquire::http::Proxy "%s";\nAcquire::https::Proxy "%s";\n' "$MOS_APT_PROXY" "$MOS_APT_PROXY" >> "$APT_TMP"
fi
if [ -n "${MOS_APT_CAINFO:-}" ]; then
    cp "$MOS_APT_CAINFO" "$MNT/tmp/build-ca.crt"
    echo 'Acquire::https::CaInfo "/tmp/build-ca.crt";' >> "$APT_TMP"
fi
SRC_BACKUP="$WORK/sources-backup"
rm -rf "$SRC_BACKUP"; mkdir -p "$SRC_BACKUP"
cp -a "$MNT/etc/apt/sources.list" "$MNT/etc/apt/sources.list.d" "$SRC_BACKUP/" 2>/dev/null || true
if [ -n "${MOS_APT_MIRROR:-}" ]; then
    grep -rl "raspbian.raspberrypi.com" "$MNT/etc/apt/sources.list" "$MNT/etc/apt/sources.list.d" 2>/dev/null | \
        xargs -r sed -i "s#http://raspbian.raspberrypi.com/raspbian/#${MOS_APT_MIRROR}#g"
fi
if [ "${MOS_APT_HTTPS:-0}" = "1" ]; then
    grep -rl "http://archive.raspberrypi.com" "$MNT/etc/apt/sources.list" "$MNT/etc/apt/sources.list.d" 2>/dev/null | \
        xargs -r sed -i "s#http://archive.raspberrypi.com#https://archive.raspberrypi.com#g"
fi

install -m 755 "$HERE/configure_microos.sh" "$MNT/tmp/configure_microos.sh"
PACKAGES="$PACKAGES" MOS_VERSION="$MOS_VERSION" chroot "$MNT" /usr/bin/env -i \
    PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LANG=C.UTF-8 \
    PACKAGES="$PACKAGES" MOS_VERSION="$MOS_VERSION" /bin/bash /tmp/configure_microos.sh

# restore apt configuration exactly as shipped
rm -f "$APT_TMP"
rm -rf "$MNT/etc/apt/sources.list.d"
cp -a "$SRC_BACKUP/sources.list.d" "$MNT/etc/apt/" 2>/dev/null || true
cp -a "$SRC_BACKUP/sources.list" "$MNT/etc/apt/" 2>/dev/null || true
rm -f "$MNT/etc/resolv.conf"
[ -f "$WORK/resolv.conf.orig" ] && cp -a "$WORK/resolv.conf.orig" "$MNT/etc/resolv.conf"
# anything written to the (unmounted) boot directory inside the chroot is discarded
find "$MNT/boot/firmware" -mindepth 1 -delete 2>/dev/null || true

for m in "$MNT/dev/pts" "$MNT/dev" "$MNT/proc" "$MNT/sys" "$MNT/run" "$MNT/tmp"; do umount -l "$m"; done
du -sh "$MNT" | sed 's/^/[MicroOS build] root filesystem: /'
umount "$MNT"

# ------------------------------------------------------------------ 5. boot partition
log "Configuring boot partition"
BOOT_OFF=$(( $(part_field "$IMG" 1 start) * 512 ))
B="$IMG@@$BOOT_OFF"
TMPB="$WORK/bootfiles"
rm -rf "$TMPB"; mkdir -p "$TMPB"
mtype -i "$B" ::/config.txt > "$TMPB/config.txt"
mtype -i "$B" ::/cmdline.txt | tr -d '\r\n' > "$TMPB/cmdline.txt"
if ! grep -q "MicroOS (MOS)" "$TMPB/config.txt"; then
    cat "$ROOT/boot/config-microos.txt" >> "$TMPB/config.txt"
fi
python3 - "$TMPB/cmdline.txt" <<'PY'
import sys
p = sys.argv[1]
args = open(p).read().split()
args = ["console=tty3" if a == "console=tty1" else a for a in args]
for extra in ("quiet", "loglevel=3", "logo.nologo", "vt.global_cursor_default=0", "consoleblank=0"):
    if extra not in args:
        args.append(extra)
open(p, "w").write(" ".join(args) + "\n")
PY
mcopy -o -i "$B" "$TMPB/config.txt" ::/config.txt
mcopy -o -i "$B" "$TMPB/cmdline.txt" ::/cmdline.txt
mcopy -o -i "$B" "$ROOT/boot/MICROOS-README.txt" ::/MICROOS-README.txt
mcopy -o -i "$B" "$ROOT/boot/microos-wifi.txt.example" ::/microos-wifi.txt.example
mlabel -i "$B" ::MICROOS >/dev/null 2>&1 || true
# the ARMv6 kernel (Pi Zero / Pi 1) is never used by the Zero 2 W
mdel -i "$B" ::/kernel.img ::/initramfs 2>/dev/null || true
log "cmdline.txt: $(cat "$TMPB/cmdline.txt")"

# ------------------------------------------------------------------ 6. shrink
log "Shrinking root filesystem"
e2fsck -pf "$LOOP" >/dev/null || [ $? -le 1 ]
resize2fs -M "$LOOP" >/dev/null 2>&1
BLOCKS=$(dumpe2fs -h "$LOOP" 2>/dev/null | awk -F: '/^Block count/{gsub(/ /,"",$2); print $2}')
BSIZE=$(dumpe2fs -h "$LOOP" 2>/dev/null | awk -F: '/^Block size/{gsub(/ /,"",$2); print $2}')
NEWBYTES=$(( BLOCKS * BSIZE + SLACK_MB * 1024 * 1024 ))
NEWBYTES=$(( (NEWBYTES + 4194303) / 4194304 * 4194304 ))   # 4 MiB aligned
resize2fs "$LOOP" $(( NEWBYTES / 1024 ))K >/dev/null 2>&1
command -v zerofree >/dev/null && zerofree "$LOOP" || true
e2fsck -pf "$LOOP" >/dev/null || [ $? -le 1 ]
detach_root
P2START=$(part_field "$IMG" 2 start)
echo "start=$P2START, size=$(( NEWBYTES / 512 ))" | sfdisk --no-reread --quiet -N 2 "$IMG" >/dev/null
truncate -s $(( P2START * 512 + NEWBYTES )) "$IMG"
log "Image ready: $IMG ($(du -h "$IMG" | cut -f1))"
