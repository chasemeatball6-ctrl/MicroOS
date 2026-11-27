"""Periodic, cheap hardware checks run from the main loop (every few seconds,
only while the screen is on): camera / USB hot-plug, low storage, low
memory, Wi-Fi state changes.  Produces notifications (Part 14)."""
import time

from . import info
from ..core import util, log
from ..storage import storage
from ..notifications.center import HIGH, LOW, NORMAL

L = log.get("monitor")


class HardwareMonitor:
    def __init__(self, shell):
        self.shell = shell
        self.cams = None
        self.usb_blocks = None
        self.last_storage_warn = 0
        self.last_mem_warn = 0
        self.wifi_state = None
        self.next_check = 0
        self.low_memory = False
        self.mem = info.meminfo()

    def check(self, now):
        if now < self.next_check:
            return
        self.next_check = now + 3.0
        sh = self.shell
        nc = sh.notifications
        # cameras
        cams = info.cameras()
        names = {d for d, _ in cams}
        if self.cams is not None:
            for d, n in cams:
                if d not in self.cams:
                    nc.post("camera", "Camera connected", n, NORMAL, key="cam:" + d)
            for d in self.cams - names:
                nc.post("camera", "Camera disconnected", d, NORMAL, key="cam:" + d)
        self.cams = names
        # USB storage
        blocks = set(storage.usb_block_names())
        if self.usb_blocks is not None and blocks != self.usb_blocks:
            added = blocks - self.usb_blocks
            for b in added:
                util.Task(self._automount, b)
            for b in self.usb_blocks - blocks:
                nc.post("files", "USB drive removed", b, LOW, key="usb:" + b)
        self.usb_blocks = blocks
        # storage (once an hour at most)
        if now - self.last_storage_warn > 3600:
            u = storage.usage("/")
            if u["total"] and u["free"] / float(u["total"]) < 0.08:
                self.last_storage_warn = now
                nc.post("storage", "Storage almost full", "%s free on the SD card" % util.human_size(u["free"]), HIGH,
                        key="lowstorage")
        # memory
        self.mem = info.meminfo()
        mode = sh.settings["power.low_memory_mode"]
        low = self.mem["available"] < 60 * 1024 * 1024 if mode == "auto" else mode == "on"
        if self.mem["total"] == 0:
            low = False
        if low != self.low_memory:
            self.low_memory = low
            if low:
                sh.reclaim_memory()
                if now - self.last_mem_warn > 600 and mode == "auto":
                    self.last_mem_warn = now
                    nc.post("sysmon", "Low memory", "Background apps were closed and animations reduced.", NORMAL,
                            key="lowmem")
        # Wi-Fi link state (sysfs, no subprocess)
        st = info.net_state("wlan0")
        if self.wifi_state is not None and st != self.wifi_state:
            if st == "up":
                nc.post("wifi", "Wi-Fi connected", "", LOW, key="wifi")
            elif self.wifi_state == "up":
                nc.post("wifi", "Wi-Fi disconnected", "", LOW, key="wifi")
        self.wifi_state = st

    def _automount(self, block):
        time.sleep(1.5)  # let partitions appear
        parts = [p for p in storage.usb_partitions() if p["disk"] == block]
        mounted = []
        for p in parts:
            if not p["mount"]:
                ok, msg = storage.mount(p["name"])
                if ok:
                    mounted.append(p["label"])
            else:
                mounted.append(p["label"])
        nc = self.shell.notifications
        if mounted:
            nc.post("files", "USB drive connected", ", ".join(mounted) + " - open Files to browse", NORMAL,
                    key="usb:" + block)
        else:
            nc.post("files", "USB device connected", block + " (no mountable filesystem)", LOW, key="usb:" + block)
