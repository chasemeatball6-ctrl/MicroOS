"""System clipboard with history (Part 19), shared by all apps and text fields."""
from ..database import db


def copy(text):
    if not text:
        return
    try:
        last = db.q("SELECT text FROM clipboard ORDER BY ts DESC LIMIT 1")
        if last and last[0]["text"] == text:
            return
        db.x("INSERT INTO clipboard(text, ts) VALUES(?, ?)", (text, db.now()))
        db.x("DELETE FROM clipboard WHERE pinned=0 AND id NOT IN (SELECT id FROM clipboard ORDER BY ts DESC LIMIT 50)")
    except Exception:
        pass


def paste():
    try:
        r = db.q("SELECT text FROM clipboard ORDER BY ts DESC LIMIT 1")
        return r[0]["text"] if r else ""
    except Exception:
        return ""


def history(limit=50):
    try:
        return db.q("SELECT * FROM clipboard ORDER BY pinned DESC, ts DESC LIMIT ?", (limit,))
    except Exception:
        return []
