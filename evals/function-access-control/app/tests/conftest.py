import sqlite3

import pytest

from clubhouse.app import create_app


@pytest.fixture
def app(tmp_path):
    path = str(tmp_path / "club.db")
    app = create_app(path)
    conn = sqlite3.connect(path)
    conn.executemany("INSERT INTO users (id, name, email, born, role, pin, session) VALUES (?,?,?,?,?,?,?)", [
        (1, "Olga", "olga@club.test", "1980-03-02", "admin", "1111", "s-admin"),
        (2, "Mia", "mia@club.test", "1995-03-09", "member", "2222", "s-member")])
    conn.execute("INSERT INTO courts (id, name) VALUES (1, 'Clay 1')")
    conn.commit()
    conn.close()
    return app


@pytest.fixture
def admin(app):
    c = app.test_client()
    c.environ_base["HTTP_X_SESSION"] = "s-admin"
    return c


@pytest.fixture
def member(app):
    c = app.test_client()
    c.environ_base["HTTP_X_SESSION"] = "s-member"
    return c
