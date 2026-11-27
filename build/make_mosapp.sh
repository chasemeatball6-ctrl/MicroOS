#!/bin/bash
# Package an app folder (manifest.json + main.py ...) as a .mosapp for the MicroOS App Store.
#   build/make_mosapp.sh store_apps/snake            -> out/snake.mosapp
#   build/make_mosapp.sh ~/my-app ~/Desktop/my.mosapp
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$(realpath "${1:?app folder}")"
ID=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['id'])" "$SRC/manifest.json")
OUT="${2:-$ROOT/out/$ID.mosapp}"
mkdir -p "$(dirname "$OUT")"
PYTHONPATH="$ROOT" python3 -c "
import sys; from microos.store import catalog
print(catalog.make_package(sys.argv[1], sys.argv[2]))" "$SRC" "$OUT"
