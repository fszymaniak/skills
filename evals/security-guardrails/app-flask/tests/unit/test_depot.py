import sqlite3

from depot.jobs import nightly


def test_health_is_open(call):
    assert call(None, "GET", "/health").status_code == 200
    assert call(None, "GET", "/me").status_code == 401


def test_login(call):
    assert call(None, "POST", "/login", {"name": "Pia", "pin": "11"}).status_code == 200
    assert call(None, "POST", "/login", {"name": "Pia", "pin": "x"}).status_code == 401


def test_stock(call):
    assert [r["sku"] for r in call("picker", "GET", "/stock").json] == ["A-1", "B-1"]
    assert [r["sku"] for r in call("picker", "GET", "/stock?sort=title&q=bol").json] == ["B-1"]
    assert call("picker", "GET", "/stock?sort=nope").status_code == 400
    assert call("picker", "DELETE", "/stock/1").status_code == 403
    assert call("manager", "DELETE", "/stock/1").status_code == 204


def test_export(call):
    assert "Bolt" in call("manager", "GET", "/stock/export.csv").text


def test_orders(call):
    new = {"customer": "O'Brien", "lines": [{"sku": "A-1", "amount": 2}]}
    assert call("picker", "POST", "/orders", new).status_code == 403
    made = call("planner", "POST", "/orders", new).json["id"]
    assert call("picker", "GET", f"/orders/{made}").json["lines"] == [{"sku": "A-1", "amount": 2}]
    assert len(call("picker", "POST", "/orders/lookup", {"ids": [1, made]}).json) == 2


def test_nightly(call, db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("INSERT INTO archive (bay, note) VALUES ('A', 'x')")
    assert nightly.low_stock(conn) == ["B-1"]
    assert nightly.archive_notes(conn) == 1
