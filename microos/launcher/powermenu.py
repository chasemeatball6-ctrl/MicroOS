"""Power menu (Part 6): lock, screen off, restart, shut down, safe mode,
recovery.  Restart and shut down always ask for confirmation."""
import pygame

from .dialogs import Dialog, Confirm


class PowerMenu(Dialog):
    def __init__(self, shell):
        self.shell = shell

    def draw(self, ui, screen):
        sh = self.shell
        t = ui.t
        self.scrim(ui, screen)
        items = [
            ("off", "Shut down", "power", t["danger"]),
            ("restart", "Restart", "restart", t["accent"]),
            ("screen", "Screen off", "display", t["text2"]),
            ("lock", "Lock", "lock", t["text2"]),
            ("safe", "Safe mode", "shield", t["warn"]),
            ("recovery", "Recovery", "recovery", t["warn"]),
        ]
        if sh.mode != "main":
            items = [i for i in items if i[0] != "lock"]
        cols = 3 if (ui.m.landscape or ui.m.wdp > 400) else 2
        rows = (len(items) + cols - 1) // cols
        cell = ui.dp(96 if not ui.m.compact else 80)
        w = min(screen.w - ui.dp(24), cols * cell + ui.dp(24))
        h = min(screen.h - ui.dp(24), rows * cell + ui.dp(56))
        card = pygame.Rect(0, 0, w, h)
        card.center = screen.center
        ui.blocker("pm:card", card)
        ui.card(card, t["surface"], 24)
        ui.label("Power", card.x + ui.dp(18), card.y + ui.dp(16), 16, t["text"], True)
        cw = (card.w - ui.dp(24)) / float(cols)
        ch = (card.h - ui.dp(52)) / float(rows)
        for i, (aid, label, icon, color) in enumerate(items):
            c = pygame.Rect(int(card.x + ui.dp(12) + (i % cols) * cw), int(card.y + ui.dp(46) + (i // cols) * ch), int(cw), int(ch))
            rid = "pm:" + aid
            ui.region(rid, c, focusable=True)
            if ui.is_pressed(rid) or ui.is_hot(rid):
                pygame.draw.rect(ui.surf, t["surface2"], c.inflate(-ui.dp(4), -ui.dp(4)), border_radius=ui.dp(14))
            rad = int(min(ui.dp(24), c.h * 0.3))
            pygame.draw.circle(ui.surf, color, (c.centerx, c.centery - ui.dp(8)), rad)
            ui.icon(icon, (c.centerx, c.centery - ui.dp(8)), rad * 0.9 / ui.m.scale, (255, 255, 255))
            ui.label(label, c.centerx, c.centery + rad - ui.dp(2), 12, t["text"], anchor="mt", maxw=c.w - 4)
            if ui.clicked(rid):
                self.close()
                self.act(aid)

    def act(self, aid):
        sh = self.shell
        if aid == "off":
            sh.dialog(Confirm("Shut down?", "Wait for the screen to go dark and the green LED to stop before "
                              "switching off power.", "Shut down", lambda: sh.power.shutdown("poweroff"), danger=True))
        elif aid == "restart":
            sh.dialog(Confirm("Restart?", "Open apps will be closed.", "Restart", lambda: sh.power.shutdown("reboot")))
        elif aid == "screen":
            sh.power.screen_off()
        elif aid == "lock":
            sh.lock_now()
        elif aid == "safe":
            sh.dialog(Confirm("Restart in safe mode?", "MicroOS starts with default theme and no startup apps so you can "
                              "fix a problem. Restart again to leave safe mode.", "Restart", lambda: sh.power.shutdown("safe")))
        elif aid == "recovery":
            sh.dialog(Confirm("Restart into recovery?", "The recovery menu can repair, reset or restore MicroOS. It works "
                              "with touch, mouse or a USB keyboard.", "Restart", lambda: sh.power.shutdown("recovery")))
