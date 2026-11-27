# Updates

MicroOS separates the **application layer** (the MicroOS interface and apps in
`/usr/lib/microos/versions/<version>`) from the **base system** (Raspberry Pi OS packages, kernel,
firmware).

## MicroOS updates (.mosupd)

* A package is a gzip'd tar with `manifest.json` (version, minimum version, release notes,
  SHA-256 of every file), `manifest.sig` (Ed25519 signature of the manifest) and `payload/`.
* Before installing, the package is verified **twice** — in the Update Center for feedback, and
  again as root by `mos-priv` on a private copy: signature against the public key built into the
  image, every checksum, no extra/missing/unsafe files, product and minimum version.
* The new version is unpacked **next to** the running one, verified again on disk, and activated by
  atomically switching the `/usr/lib/microos/current` symlink. The bootloader, kernel and firmware
  are never touched.
* The interface restarts on the new version. If it fails to start three times, `mos-session`
  **rolls back automatically**. After 30 s of stable running the update is confirmed and recorded in
  the history.
* The previous version and the factory version (1.0.0) are kept for manual rollback
  (Update Center → *Roll back*, or Recovery → *Reinstall MicroOS*).

### Installing

* **Online**: set an update index URL in Settings → Updates, then Update Center → *Check for updates*.
  The index is JSON: `{"versions": [{"version": "1.0.1", "url": "https://…/MicroOS-1.0.1.mosupd",
  "sha256": "…", "notes": "…"}]}`. The download's SHA-256 is checked before the signature check.
  No server is configured by default — MicroOS never contacts one on its own.
* **Offline**: copy a `.mosupd` file to Downloads (e.g. via File Sharing) or a USB drive; Update
  Center lists it under *Install from file* (or tap the file in Files).

### Creating an update (developers)

```bash
build/make_update.sh 1.0.1 "Fixes and improvements"
```

This signs with `build/keys/microos-update-private.pem` (created on the first build, never shipped).
Images only accept packages signed with the key pair they were built with.

## Base system updates

Update Center → *Update system packages* runs `apt-get update && apt-get full-upgrade` through the
privileged helper (needs internet; can take 10–30 minutes on the Zero 2 W). These are Raspberry Pi
OS security and bug-fix updates from the official repositories.
