import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL, born TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'member', pin TEXT NOT NULL, session TEXT);
CREATE TABLE IF NOT EXISTS courts (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, open INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS bookings (
  id INTEGER PRIMARY KEY, court_id INTEGER NOT NULL, user_id INTEGER NOT NULL, slot TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ledger (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, cents INTEGER NOT NULL, kind TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS announcements (id INTEGER PRIMARY KEY, body TEXT NOT NULL);
"""


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DB_PATH"])
    return g.db


def rows(sql, params=()):
    return [dict(r) for r in get_db().execute(sql, params).fetchall()]


def write(sql, params=()):
    cur = get_db().execute(sql, params)
    get_db().commit()
    return cur
