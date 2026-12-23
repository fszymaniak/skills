import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS staff (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL,
  team TEXT NOT NULL, api_token TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS parts (
  id INTEGER PRIMARY KEY, sku TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
  category TEXT NOT NULL, price_cents INTEGER NOT NULL, stock INTEGER NOT NULL DEFAULT 0,
  attrs TEXT NOT NULL DEFAULT '{}', hidden INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS suppliers (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS deliveries (
  id INTEGER PRIMARY KEY, supplier TEXT NOT NULL, sku TEXT NOT NULL, qty INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS supplier_totals (
  supplier TEXT NOT NULL, total INTEGER NOT NULL);
"""

TABLES = ("staff", "parts", "suppliers", "deliveries")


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


def table_sizes():
    return {t: rows(f"SELECT count(*) AS n FROM {t}")[0]["n"] for t in TABLES}
