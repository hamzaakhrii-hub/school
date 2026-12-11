"""SQLite data-access helpers. All SQL uses bound parameters (no string-built values)."""
import sqlite3
from pathlib import Path

from flask import current_app, g


def connect(path):
    conn = sqlite3.connect(path, detect_types=0, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE_PATH"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def rows(sql, args=()):
    return [dict(r) for r in get_db().execute(sql, args).fetchall()]


def row(sql, args=()):
    r = get_db().execute(sql, args).fetchone()
    return dict(r) if r else None


def scalar(sql, args=()):
    r = get_db().execute(sql, args).fetchone()
    return r[0] if r else None


def execute(sql, args=()):
    cur = get_db().execute(sql, args)
    return cur.lastrowid


def commit():
    get_db().commit()


def init_schema(conn):
    schema = (Path(__file__).parent / "schema.sql").read_text()
    conn.executescript(schema)
    conn.commit()


def get_setting(key, default=None):
    v = scalar("SELECT value FROM settings WHERE key = ?", (key,))
    return v if v is not None else default


def paginate(sql, args, page, per_page):
    """Return (items, total) for a SELECT statement."""
    total = scalar(f"SELECT COUNT(*) FROM ({sql})", args)
    items = rows(f"{sql} LIMIT ? OFFSET ?", (*args, per_page, (page - 1) * per_page))
    return items, total
