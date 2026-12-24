import sqlite3

import pytest

from tradepost.app import create_app
from tradepost.jobs import refresh_views, sizes


@pytest.fixture
def path(tmp_path):
    return str(tmp_path / "t.db")


@pytest.fixture
def client(path):
    app = create_app(path)
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO accounts VALUES (1, 'North', 'Oslo', 'k-north')")
    conn.executemany("INSERT INTO products VALUES (?,?,?,?,?,?)",
                     [(1, "B-1", "Bolt", 50, 900, 0), (2, "M-1", "Motor", 12000, 3, 0)])
    conn.commit()
    conn.close()
    c = app.test_client()
    c.environ_base["HTTP_X_KEY"] = "k-north"
    return c


def test_needs_key(client):
    assert client.get("/products", headers={"X-Key": "no"}).status_code == 401


def test_filter_and_sort(client):
    assert [p["id"] for p in client.get("/products?price__gt=100").json] == [2]
    assert [p["id"] for p in client.get("/products?sort=price&dir=desc").json] == [2, 1]
    assert [p["id"] for p in client.get("/products?sort=price * stock").json] == [2, 1]


def test_pick(client):
    assert [p["id"] for p in client.post("/products/pick", json={"ids": [2]}).json] == [2]


def test_prices(client):
    client.post("/products/prices", json={"prices": {"1": 60}})
    assert client.get("/products/1").json["price"] == 60


def test_orders_and_views(client, path):
    client.post("/orders", json={"product_id": 1, "qty": 4, "note": "gate 2", "city": "Oslo", "placed": "2026-01-05"})
    assert len(client.get("/orders/search?note=gate&city=Os").json) == 1
    client.post("/orders/views", json={"title": "mine", "columns": ["id", "qty"]})
    refresh_views(path)
    assert client.get("/orders/views").json[0]["result"] == '[{"id": 1, "qty": 4}]'
    assert sizes(path)["orders"] == 1


def test_archive(client):
    assert client.get("/orders/archive/2024").json == []
    assert client.get("/orders/archive/1999").status_code == 404
