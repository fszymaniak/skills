import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS people (id INTEGER PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL,
  pin TEXT NOT NULL DEFAULT '', session TEXT);
CREATE TABLE IF NOT EXISTS stock (id INTEGER PRIMARY KEY, sku TEXT NOT NULL, title TEXT NOT NULL,
  bay TEXT NOT NULL DEFAULT 'A', amount INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, customer TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'new',
  due TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS order_lines (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, sku TEXT NOT NULL,
  amount INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS notices (id INTEGER PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS archive (id INTEGER PRIMARY KEY, bay TEXT NOT NULL, note TEXT NOT NULL);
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
    return [dict(r) for r in get_db().execute(sql, params)]


def one(sql, params=()):
    found = rows(sql, params)
    return found[0] if found else None


def write(sql, params=()):
    cur = get_db().execute(sql, params)
    get_db().commit()
    return cur
