"""Graphical recovery mode: the normal MicroOS engine in safe theme with the
Recovery app as the only screen (keyboard, mouse and touch all work)."""
from ..core.config import Settings


def run_recovery(backend="auto", size=None):
    from ..launcher.shell import Shell
    settings = Settings()
    shell = Shell(backend, size, "recovery", settings)
    shell.run()
    return 0
