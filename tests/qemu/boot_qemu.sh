#!/bin/bash
# Prepare and boot a MicroOS image in QEMU (raspi3b), then run orchestrate.sh for screenshots.
set -euo pipefail
IMG="$(realpath "${1:?image}")"
D="$(cd "$(dirname "$0")" && pwd)"
export MTOOLS_SKIP_CHECK=1
OFF=$(( $(sfdisk -J "$IMG" | python3 -c "import json,sys;print(json.load(sys.stdin)['partitiontable']['partitions'][0]['start'])") * 512 ))
for f in kernel8.img bcm2710-rpi-3-b.dtb; do mcopy -o -i "$IMG@@$OFF" "::/$f" "$D/"; done
cp --sparse=always "$IMG" "$D/test.img"
truncate -s 4G "$D/test.img"
"$D/orchestrate.sh"
