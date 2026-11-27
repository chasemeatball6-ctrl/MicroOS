"""MOS Storage Manager: SD card usage, per-folder usage, USB drives (mount,
safe removal), cache cleanup, storage warnings."""
import pygame

from ..core import util, paths
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm
from ..settings.form import Form
from ..storage import storage


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.task = None
        self.data = None
        self.op = None

    def open(self, intent=None):
        self.refresh()

    def resume(self):
        self.refresh()

    def refresh(self):
        def run():
            return {"sd": storage.usage("/"), "boot": storage.usage(paths.BOOT_DIR), "card": storage.sd_info(),
                    "cats": storage.category_sizes(), "usb": storage.usb_partitions()}
        self.task = util.Task(run)

    def draw(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "Storage", [("refresh", "refresh")])
        if act == "refresh":
            self.refresh()
        if self.task and self.task.done:
            self.data = self.task.result
            self.task = None
        if self.op and self.op.done:
            self.toast(self.op.result if not self.op.error else self.op.error)
            self.op = None
            self.refresh()
        if not self.data:
            ui.spinner(content.center)
            return
        d = self.data
        f = Form(ui, content, "stor:form")
        sd = d["sd"]
        frac = sd["used"] / float(sd["total"]) if sd["total"] else 0
        colors = [t["accent"], t["accent2"], t["ok"], t["warn"], (236, 72, 153), (20, 184, 166), t["text3"]]

        def bar(r):
            ui.label("%s free" % util.human_size(sd["free"]), r.x + ui.dp(12), r.y + ui.dp(4), 22, t["text"], True)
            ui.label("of %s on the SD card (%d%% used)" % (util.human_size(sd["total"]), frac * 100), r.x + ui.dp(12),
                     r.y + ui.dp(36), 12, t["text2"])
            br = pygame.Rect(r.x + ui.dp(12), r.y + ui.dp(60), r.w - ui.dp(24), ui.dp(12))
            pygame.draw.rect(ui.surf, t["surface3"], br, border_radius=br.h // 2)
            x = br.x
            cats = d["cats"]
            other = max(0, sd["used"] - sum(cats.values()))
            for i, (name, size) in enumerate(list(cats.items()) + [("System & apps", other)]):
                w = int(br.w * size / float(sd["total"])) if sd["total"] else 0
                if w > 0:
                    pygame.draw.rect(ui.surf, colors[i % len(colors)], (x, br.y, w, br.h))
                    x += w
        f.custom(ui.dp(84), bar)
        if frac > 0.9:
            f.text("Storage is almost full. Delete videos or clear caches to keep MicroOS running smoothly.", color=t["danger"])
        f.section("Usage")
        other = max(0, sd["used"] - sum(d["cats"].values()))
        for i, (name, size) in enumerate(list(d["cats"].items()) + [("System & apps", other)]):
            if f.row(name, None, "folder" if name in paths.USER_DIRS else "storage", util.human_size(size),
                     icon_color=colors[i % len(colors)]):
                if name in paths.USER_DIRS:
                    self.shell.launch("files", {"path": paths.USER_DIRS[name]})
        f.section("SD card")
        f.info("Card", d["card"].get("model", "microSD"))
        f.info("Capacity", util.human_size(d["card"].get("size", 0)))
        f.info("Boot partition free", util.human_size(d["boot"]["free"]))
        f.section("USB drives")
        if not d["usb"]:
            f.text("No USB drives connected.")
        for p in d["usb"]:
            if f.row(p["label"], "%s · %s · %s" % (util.human_size(p["size"]), p["fstype"], p["mount"] or "not mounted"), "usb",
                     "Eject" if p["mount"] else "Mount"):
                if p["mount"]:
                    self.op = util.Task(lambda p=p: "Safe to remove" if storage.eject(p["disk"])[0] else "Eject failed")
                else:
                    self.op = util.Task(lambda p=p: "Mounted" if storage.mount(p["name"])[0] else "Mount failed")
        f.section("Clean up")
        if f.row("Clear caches and thumbnails", util.human_size(util.dir_size(paths.CACHE_DIR)), "trash"):
            n = storage.clear_cache()
            self.toast("Freed %s" % util.human_size(n))
            self.refresh()
        if f.row("Open Downloads", None, "download"):
            self.shell.launch("files", {"path": paths.USER_DIRS["Downloads"]})
        f.finish()
