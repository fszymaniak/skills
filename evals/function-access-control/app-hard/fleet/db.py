import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL, session TEXT);
CREATE TABLE IF NOT EXISTS vehicles (
  id INTEGER PRIMARY KEY, plate TEXT NOT NULL, model TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'ready',
  lat REAL NOT NULL DEFAULT 0, lon REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tariffs (id INTEGER PRIMARY KEY, name TEXT NOT NULL, cents INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS services (id INTEGER PRIMARY KEY, vehicle_id INTEGER NOT NULL, note TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS bookings (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, vehicle_id INTEGER NOT NULL, day TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invoices (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, cents INTEGER NOT NULL, kind TEXT NOT NULL DEFAULT 'rental');
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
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


def one(sql, params=()):
    found = rows(sql, params)
    return found[0] if found else None


def write(sql, params=()):
    cur = get_db().execute(sql, params)
    get_db().commit()
    return cur
