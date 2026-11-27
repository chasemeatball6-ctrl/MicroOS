"""Lightweight SQLite store for notes, contacts, events, notifications, clipboard.

One file, WAL journal (robust against power loss), created lazily.
"""
import os
import sqlite3
import threading
import time

from ..core import paths

SCHEMA = """
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, title TEXT, body TEXT,
    pinned INTEGER DEFAULT 0, color TEXT DEFAULT '', updated REAL);
CREATE TABLE IF NOT EXISTS contacts(id INTEGER PRIMARY KEY, name TEXT, phone TEXT,
    email TEXT, notes TEXT, favorite INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, day TEXT, time TEXT,
    title TEXT, notes TEXT);
CREATE TABLE IF NOT EXISTS alarms(id INTEGER PRIMARY KEY, hhmm TEXT, label TEXT,
    days TEXT DEFAULT '', enabled INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY, app TEXT, title TEXT,
    body TEXT, priority INTEGER DEFAULT 1, ts REAL, read INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS clipboard(id INTEGER PRIMARY KEY, text TEXT, ts REAL,
    pinned INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS downloads(id INTEGER PRIMARY KEY, url TEXT, path TEXT,
    size INTEGER, status TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS crashes(id INTEGER PRIMARY KEY, app TEXT, error TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
"""

_conn = None
_lock = threading.RLock()


def conn():
    global _conn
    with _lock:
        if _conn is None:
            os.makedirs(paths.DATA_DIR, exist_ok=True)
            _conn = sqlite3.connect(os.path.join(paths.DATA_DIR, "mos.db"), check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _conn.execute("PRAGMA journal_mode=WAL")
            _conn.execute("PRAGMA synchronous=NORMAL")
            _conn.executescript(SCHEMA)
        return _conn


def q(sql, args=()):
    with _lock:
        return [dict(r) for r in conn().execute(sql, args).fetchall()]


def x(sql, args=()):
    with _lock:
        c = conn()
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid


def close():
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
            _conn = None


def now():
    return time.time()
