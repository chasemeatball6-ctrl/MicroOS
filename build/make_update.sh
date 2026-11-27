#!/bin/bash
# Build a signed MicroOS update package from the current source tree.
#   build/make_update.sh 1.0.1 "Release notes"   ->  out/MicroOS-1.0.1.mosupd
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(dirname "$HERE")"
VER="${1:?version, e.g. 1.0.1}"; NOTES="${2:-}"
"$HERE/make_keys.sh"
mkdir -p "$ROOT/out"
OUT="$ROOT/out/MicroOS-$VER.mosupd"
cd "$ROOT"
python3 -c "
import sys; sys.path.insert(0, '$ROOT')
from microos.updates import package
package.build('$ROOT', '$OUT', '$VER', '$HERE/keys/microos-update-private.pem', notes='''$NOTES''')
"
sha256sum "$OUT" | tee "$OUT.sha256"
