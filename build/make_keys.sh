#!/bin/bash
# Create the update signing key pair if it does not exist yet.
set -euo pipefail
K="$(cd "$(dirname "$0")" && pwd)/keys"
mkdir -p "$K"
if [ ! -f "$K/microos-update-private.pem" ]; then
    openssl genpkey -algorithm ed25519 -out "$K/microos-update-private.pem"
    chmod 600 "$K/microos-update-private.pem"
    openssl pkey -in "$K/microos-update-private.pem" -pubout -out "$K/microos-update-public.pem"
    echo "Created new update signing keys in $K"
fi
