"""Text-mode recovery menu (Part 17): works with only a USB keyboard and any
screen that shows the Linux console - used when the graphical interface
cannot start at all.  Run as root by mos-session / mos-recovery-tui."""
import curses
import os
import subprocess
import sys

from . import tools

ITEMS = [
    ("Restart normally", "reboot"),
    ("Restart in safe mode", "safe"),
    ("Try to start the graphical interface", "gui"),
    ("Startup diagnosis", tools.startup_report),
    ("Repair app configuration", tools.repair_config),
    ("Reset interface settings (theme, scaling, touch, layout)", tools.reset_interface),
    ("Reset ALL MicroOS settings (files kept)", tools.reset_all_settings),
    ("Roll back last MicroOS update", "rollback"),
    ("Reinstall factory MicroOS version", "factory-version"),
    ("Check SD card on next boot", "fsck"),
    ("Disk space", tools.disk_report),
    ("Memory", tools.memory_report),
    ("Display diagnostics", tools.display_report),
    ("USB diagnostics", tools.usb_report),
    ("Camera diagnostics", tools.camera_report),
    ("Network diagnostics", tools.network_report),
    ("View system log", tools.logs),
    ("Enable SSH maintenance", "ssh"),
    ("Open a root shell (type exit to return)", "shell"),
    ("Shut down", "poweroff"),
]

HELPER = "/usr/lib/microos/bin/mos-priv"


def helper(*args):
    p = subprocess.run([HELPER] + list(args), capture_output=True, text=True)
    return (p.stdout + p.stderr).strip() or ("OK" if p.returncode == 0 else "failed")


def show_text(scr, title, text):
    lines = []
    h, w = scr.getmaxyx()
    for ln in text.splitlines() or [""]:
        while len(ln) > w - 2:
            lines.append(ln[:w - 2])
            ln = ln[w - 2:]
        lines.append(ln)
    top = 0
    while True:
        scr.erase()
        scr.addnstr(0, 0, " %s  (arrows/PgUp/PgDn scroll, q or Esc to return) " % title, w - 1, curses.A_REVERSE)
        for i, ln in enumerate(lines[top:top + h - 2]):
            scr.addnstr(i + 1, 1, ln, w - 2)
        scr.refresh()
        k = scr.getch()
        if k in (ord("q"), 27, 10, curses.KEY_ENTER):
            return
        if k == curses.KEY_DOWN:
            top = min(max(0, len(lines) - h + 2), top + 1)
        elif k == curses.KEY_UP:
            top = max(0, top - 1)
        elif k == curses.KEY_NPAGE:
            top = min(max(0, len(lines) - h + 2), top + h - 3)
        elif k == curses.KEY_PPAGE:
            top = max(0, top - h + 3)


def menu(scr):
    curses.curs_set(0)
    sel = 0
    while True:
        h, w = scr.getmaxyx()
        scr.erase()
        scr.addnstr(0, 0, " MOS RECOVERY - MicroOS ".center(w - 1), w - 1, curses.A_REVERSE | curses.A_BOLD)
        scr.addnstr(1, 1, "Use Up/Down and Enter. Works without touchscreen.", w - 2)
        start = max(0, sel - (h - 5))
        for i, (label, _) in enumerate(ITEMS[start:start + h - 4]):
            idx = start + i
            scr.addnstr(3 + i, 2, ("> " if idx == sel else "  ") + label, w - 4, curses.A_REVERSE if idx == sel else 0)
        scr.refresh()
        k = scr.getch()
        if k in (curses.KEY_UP, ord("k")):
            sel = (sel - 1) % len(ITEMS)
        elif k in (curses.KEY_DOWN, ord("j"), 9):
            sel = (sel + 1) % len(ITEMS)
        elif k in (10, 13, curses.KEY_ENTER):
            label, act = ITEMS[sel]
            if callable(act):
                scr.erase()
                scr.addnstr(0, 0, "Working…", w - 1)
                scr.refresh()
                try:
                    out = act()
                except Exception as e:  # keep the menu alive whatever happens
                    out = "Error: %s" % e
                show_text(scr, label, out)
            elif act in ("reboot", "poweroff", "safe"):
                helper("recovery-clear")
                helper({"reboot": "reboot", "poweroff": "poweroff", "safe": "reboot-safe"}[act])
                return
            elif act == "gui":
                helper("recovery-clear")
                return "gui"
            elif act == "rollback":
                show_text(scr, label, helper("rollback"))
            elif act == "factory-version":
                show_text(scr, label, helper("reinstall-factory"))
            elif act == "fsck":
                show_text(scr, label, helper("fsck-next-boot"))
            elif act == "ssh":
                show_text(scr, label, helper("ssh", "on") + "\n\nLog in as user 'mos' (default password 'microos').")
            elif act == "shell":
                curses.endwin()
                os.system("/bin/bash -l")
                scr = curses.initscr()


def main():
    if os.environ.get("HOME") is None:
        os.environ["HOME"] = "/home/mos"
    os.environ.setdefault("MOS_HOME", "/home/mos")
    res = curses.wrapper(menu)
    return 3 if res == "gui" else 0


if __name__ == "__main__":
    sys.exit(main())
