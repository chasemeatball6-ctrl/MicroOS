"""Client for the privileged helper (/usr/lib/microos/bin/mos-priv).

The UI runs as the unprivileged user ``mos``. A single sudoers rule lets it
run exactly one root-owned helper which validates every action and argument
(see rootfs/usr/lib/microos/bin/mos-priv). In the simulator every privileged
action is reported as unavailable instead of being faked.
"""
import os

from . import paths, util, log

L = log.get("priv")


def available():
    return paths.on_device() and os.path.exists(paths.PRIV_HELPER)


def call(action, *args, timeout=30, input=None):
    if not available():
        return 1, "", "Not available in the simulator"
    cmd = ["sudo", "-n", paths.PRIV_HELPER, action] + [str(a) for a in args]
    rc, out, err = util.run(cmd, timeout=timeout, input=input)
    if rc != 0:
        L.warning("priv %s failed (%s): %s", action, rc, err.strip())
    return rc, out, err
