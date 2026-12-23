import sqlite3

import pytest

from stockroom.app import create_app


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "stock.db")


@pytest.fixture
def client(db_path):
    app = create_app(db_path)
    conn = sqlite3.connect(db_path)
    conn.executemany("INSERT INTO staff (id, name, email, team, api_token) VALUES (?,?,?,?,?)", [
        (1, "Ada", "ada@example.test", "ops", "t-ada"),
        (2, "Bo", "bo@example.test", "ops", "t-bo")])
    conn.executemany("INSERT INTO parts (id, sku, name, category, price_cents, stock) VALUES (?,?,?,?,?,?)", [
        (1, "B-1", "Bolt", "fixings", 50, 900), (2, "M-1", "Motor", "drives", 12000, 3)])
    conn.commit()
    conn.close()
    c = app.test_client()
    c.environ_base["HTTP_X_TOKEN"] = "t-ada"
    return c
