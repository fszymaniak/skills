import sqlite3

import pytest

from depot.app import create_app


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "d.db")


@pytest.fixture
def call(db_path):
    app = create_app(db_path)
    conn = sqlite3.connect(db_path)
    conn.executemany("INSERT INTO people (id, name, role, pin, session) VALUES (?,?,?,?,?)", [
        (1, "Pia", "picker", "11", "s-picker"), (2, "Pol", "planner", "22", "s-planner"),
        (3, "Max", "manager", "33", "s-manager")])
    conn.execute("INSERT INTO stock (id, sku, title, amount) VALUES (1, 'B-1', 'Bolt', 3), (2, 'A-1', 'Anchor', 9)")
    conn.execute("INSERT INTO orders (id, customer) VALUES (1, 'Acme')")
    conn.commit()
    conn.close()

    def go(who, method, url, json=None):
        return app.test_client().open(url, method=method, json=json, headers={"X-Session": "s-" + who} if who else {})
    return go
