# Update signing keys

`make_keys.sh` creates an Ed25519 key pair the first time the image is built:

* `microos-update-public.pem` - copied into every image (`/usr/lib/microos/keys/update-public.pem`)
* `microos-update-private.pem` - **keep secret, never commit** (git-ignored); used by `make_update.sh`

Images only accept `.mosupd` update packages signed with the private key that
matches the public key they were built with.
