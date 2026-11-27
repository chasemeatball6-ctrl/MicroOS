"""Notification center (Part 14).

In-memory list for the shade, persisted history in SQLite, heads-up banners
for high priority notifications, persistent (ongoing) system notifications
keyed by name, and Do Not Disturb.
"""
import time

from ..database import db
from ..core import log

L = log.get("notify")

LOW, NORMAL, HIGH = 0, 1, 2


class Notification:
    _next = 1

    def __init__(self, app, title, body="", priority=NORMAL, key=None, persistent=False, action=None):
        self.id = Notification._next
        Notification._next += 1
        self.app, self.title, self.body = app, title, body
        self.priority, self.key, self.persistent = priority, key, persistent
        self.action = action   # callable when tapped
        self.ts = time.time()


class NotificationCenter:
    def __init__(self, shell):
        self.shell = shell
        self.items = []
        self.banner = None
        self.banner_until = 0.0
        self.unread = 0

    def post(self, app, title, body="", priority=NORMAL, key=None, persistent=False, action=None):
        s = self.shell.settings
        muted = set(s.get("notify.muted_apps", []) or [])
        if app in muted and not persistent:
            return None
        if key:
            self.items = [n for n in self.items if n.key != key]
        n = Notification(app, title, body, priority, key, persistent, action)
        self.items.insert(0, n)
        del self.items[60:]
        if not persistent:
            self.unread += 1
            try:
                db.x("INSERT INTO notifications(app,title,body,priority,ts) VALUES(?,?,?,?,?)",
                     (app, title, body, priority, n.ts))
            except Exception:
                L.exception("history write failed")
        dnd = s["notify.dnd"]
        if (priority >= HIGH or (priority >= NORMAL and not persistent)) and not (dnd and priority < HIGH + 1):
            self.banner = n
            self.banner_until = time.monotonic() + 4.0
            if s["sound.notifications"] and not dnd:
                self.shell.sound.notify()
        self.shell.wake()
        return n

    def remove(self, key=None, nid=None):
        self.items = [n for n in self.items if not ((key and n.key == key) or (nid and n.id == nid))]
        if self.banner and ((key and self.banner.key == key) or (nid and self.banner.id == nid)):
            self.banner = None

    def clear(self):
        self.items = [n for n in self.items if n.persistent]
        self.unread = 0
        self.banner = None

    def history(self, limit=100):
        try:
            return db.q("SELECT * FROM notifications ORDER BY ts DESC LIMIT ?", (limit,))
        except Exception:
            return []

    def prune(self):
        days = self.shell.settings["notify.history_days"]
        try:
            db.x("DELETE FROM notifications WHERE ts < ?", (time.time() - days * 86400,))
        except Exception:
            pass
