#!/bin/bash
# MicroOS - complete, reproducible image build.
#
#   sudo build/install_dependencies.sh     # once
#   sudo build/build_microos.sh            # every build
#
# Produces in out/:
#   MicroOS-<version>.img        raw SD-card image
#   MicroOS-<version>.img.xz     compressed image (select this in Raspberry Pi Imager)
#   *.sha256                     checksums
#   test-report.txt              results of build/test_image.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
source "$HERE/config.env"
OUT="${MOS_OUT:-$ROOT/out}"
WORK="${MOS_WORK:-$HERE/work}"
[ "$(id -u)" -eq 0 ] || { echo "Run as root: sudo $0"; exit 1; }
mkdir -p "$OUT"

echo "== 1/4 unit tests (host)"
( cd "$ROOT" && python3 -m unittest discover -s tests -p 'test_unit*.py' -q ) || { echo "unit tests failed"; exit 1; }

echo "== 2/4 create image"
MOS_WORK="$WORK" "$HERE/create_image.sh"

echo "== 3/4 test image"
MOS_TEST_REPORT="$OUT/test-report.txt" "$HERE/test_image.sh" "$WORK/$IMG_NAME.img"

echo "== 4/4 compress + checksums"
NAME="$IMG_NAME-$MOS_VERSION"
mv "$WORK/$IMG_NAME.img" "$OUT/$NAME.img"
xz -T0 -9 -k -f "$OUT/$NAME.img"
( cd "$OUT" && sha256sum "$NAME.img" > "$NAME.img.sha256" && sha256sum "$NAME.img.xz" > "$NAME.img.xz.sha256" )
# convenience names used by the documentation
ln -sf "$NAME.img" "$OUT/MicroOS.img"
ln -sf "$NAME.img.xz" "$OUT/MicroOS.img.xz"
# Raspberry Pi Imager custom repository entry
python3 - "$OUT/$NAME.img" "$OUT/$NAME.img.xz" "$OUT/os_list_microos.json" "$MOS_VERSION" <<'PY'
import hashlib, json, os, sys, datetime
img, xz, out, ver = sys.argv[1:]
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
entry = {"name": "MicroOS %s" % ver, "description": "MicroOS (MOS) - Android-inspired OS for Raspberry Pi Zero 2 W",
         "url": "https://YOUR-SERVER/" + os.path.basename(xz), "icon": "", "release_date": datetime.date.today().isoformat(),
         "extract_size": os.path.getsize(img), "extract_sha256": sha(img), "image_download_size": os.path.getsize(xz),
         "image_download_sha256": sha(xz), "devices": ["pi2-32bit", "pi3-32bit"], "init_format": "cloudinit"}
json.dump({"os_list": [entry]}, open(out, "w"), indent=2)
PY
ls -lh "$OUT"
echo "Done. Flash $OUT/$NAME.img.xz with Raspberry Pi Imager (Choose OS > Use custom)."
