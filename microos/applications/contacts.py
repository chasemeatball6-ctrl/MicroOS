"""MOS Contacts: offline address book (name, phone, email, notes,
favourites) with search, alphabetical list and share-as-QR (vCard)."""
import pygame

from ..database import db
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm
from ..settings.form import Form


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.q = ""
        self.cur = None
        self.edit = None

    def open(self, intent=None):
        if intent and intent.get("contact"):
            self.cur = intent["contact"]

    def back(self):
        if self.edit is not None:
            self.edit = None
            return True
        if self.cur is not None:
            self.cur = None
            return True
        return False

    def draw(self, ui, rect):
        if self.edit is not None:
            return self.draw_edit(ui, rect)
        two = ui.m.two_pane
        if two:
            lw = int(rect.w * 0.4)
            self.draw_list(ui, pygame.Rect(rect.x, rect.y, lw, rect.h))
            r = pygame.Rect(rect.x + lw, rect.y, rect.w - lw, rect.h)
            pygame.draw.line(ui.surf, ui.t["divider"], r.topleft, r.bottomleft)
            if self.cur:
                self.draw_detail(ui, r, back=False)
            else:
                ui.empty(r, "contacts", "Select a contact")
        elif self.cur:
            self.draw_detail(ui, rect)
        else:
            self.draw_list(ui, rect)

    def draw_list(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "Contacts", [("add", "plus")])
        if act == "add":
            self.edit = {"id": None, "name": "", "phone": "", "email": "", "notes": ""}
        self.q, _ = ui.text_field("ct:q", (content.x + ui.dp(8), content.y, content.w - ui.dp(16), ui.dp(38)), self.q, "Search contacts")
        body = pygame.Rect(content.x, content.y + ui.dp(44), content.w, content.h - ui.dp(44))
        rows = db.q("SELECT * FROM contacts WHERE name LIKE ? OR phone LIKE ? OR email LIKE ? ORDER BY favorite DESC, name COLLATE NOCASE",
                    ("%" + self.q + "%",) * 3)
        if not rows:
            ui.empty(body, "contacts", "No contacts", "Tap + to add someone.")
            return
        f = Form(ui, body, "ct:list")
        letter = None
        for c in rows:
            l = "★" if c["favorite"] else (c["name"][:1].upper() or "#")
            if l != letter:
                letter = l
                f.section("Favourites" if l == "★" else l)
            if f.row(c["name"], c["phone"] or c["email"] or "", "user", None):
                self.cur = c["id"]
        f.finish()

    def draw_detail(self, ui, rect, back=True):
        t = ui.t
        rows = db.q("SELECT * FROM contacts WHERE id=?", (self.cur,))
        if not rows:
            self.cur = None
            return
        c = rows[0]
        content, act = self.header(ui, rect, "", [("fav", "star" if c["favorite"] else "star_o"), ("qr", "qr"), ("edit", "edit"),
                                                  ("del", "trash")], back=back)
        if act == "fav":
            db.x("UPDATE contacts SET favorite=1-favorite WHERE id=?", (c["id"],))
        elif act == "edit":
            self.edit = dict(c)
        elif act == "del":
            self.shell.dialog(Confirm("Delete %s?" % c["name"], "", "Delete",
                                      lambda: (db.x("DELETE FROM contacts WHERE id=?", (c["id"],)), setattr(self, "cur", None)), danger=True))
        elif act == "qr":
            vcard = "BEGIN:VCARD\nVERSION:3.0\nFN:%s\nTEL:%s\nEMAIL:%s\nEND:VCARD" % (c["name"], c["phone"] or "", c["email"] or "")
            self.shell.launch("qrgen", {"text": vcard})
        f = Form(ui, content, "ct:det")

        def head(r):
            pygame.draw.circle(ui.surf, t["accent"], (r.centerx, r.y + ui.dp(36)), ui.dp(32))
            ui.label((c["name"][:1] or "?").upper(), r.centerx, r.y + ui.dp(36), 26, (255, 255, 255), True, anchor="c")
            ui.label(c["name"], r.centerx, r.y + ui.dp(76), 18, t["text"], True, anchor="mt", maxw=r.w - ui.dp(16))
        f.custom(ui.dp(108), head)
        f.info("Phone", c["phone"] or "-")
        f.info("Email", c["email"] or "-")
        if c["notes"]:
            f.section("Notes")
            f.text(c["notes"])
        f.finish()

    def draw_edit(self, ui, rect):
        e = self.edit
        content, act = self.header(ui, rect, "New contact" if not e["id"] else "Edit contact", [("save", "check")])
        f = Form(ui, content, "ct:edit")
        f.section("Name")
        e["name"], _ = f.field(e["name"] or "", "Name")
        f.section("Phone")
        e["phone"], _ = f.field(e["phone"] or "", "Phone number")
        f.section("Email")
        e["email"], _ = f.field(e["email"] or "", "Email address")
        f.section("Notes")
        e["notes"], _ = f.field(e["notes"] or "", "Notes")
        if f.button("Save", "filled") or act == "save":
            if not e["name"].strip():
                self.toast("Name is required")
            else:
                if e["id"]:
                    db.x("UPDATE contacts SET name=?, phone=?, email=?, notes=? WHERE id=?",
                         (e["name"].strip(), e["phone"], e["email"], e["notes"], e["id"]))
                    self.cur = e["id"]
                else:
                    self.cur = db.x("INSERT INTO contacts(name, phone, email, notes) VALUES(?,?,?,?)",
                                    (e["name"].strip(), e["phone"], e["email"], e["notes"]))
                self.edit = None
                ui.focus = None
        f.finish()
