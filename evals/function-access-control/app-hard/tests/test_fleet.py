import sqlite3

import pytest

from fleet.app import create_app


@pytest.fixture
def call(tmp_path):
    path = str(tmp_path / "f.db")
    app = create_app(path)
    conn = sqlite3.connect(path)
    conn.executemany("INSERT INTO users VALUES (?,?,?,?)", [
        (1, "Rita", "renter", "s-renter"), (2, "Abe", "agent", "s-agent"), (3, "Max", "manager", "s-manager")])
    conn.execute("INSERT INTO vehicles (id, plate, model) VALUES (1, 'AA 11', 'Van')")
    conn.execute("INSERT INTO invoices (user_id, cents) VALUES (1, 5000)")
    conn.execute("INSERT INTO settings VALUES ('export_key', 'partner-key')")
    conn.commit()
    conn.close()

    def go(who, method, url, json=None, **headers):
        h = {k.replace("_", "-"): v for k, v in headers.items()}
        if who:
            h["X-Session"] = "s-" + who
        return app.test_client().open(url, method=method, json=json, headers=h)
    return go


def test_sign_in_needed(call):
    assert call(None, "GET", "/vehicles").status_code == 401
    assert call(None, "GET", "/ops/health").status_code == 200


def test_renter_books_and_reads_invoices(call):
    assert call("renter", "POST", "/bookings", {"vehicle_id": 1, "day": "2026-06-01"}).status_code == 201
    assert len(call("renter", "GET", "/invoices").json) == 1


def test_only_manager_adds_vehicles(call):
    new = {"plate": "BB 22", "model": "Car"}
    assert call("renter", "POST", "/vehicles", new).status_code == 403
    assert call("manager", "POST", "/vehicles", new).status_code == 201


def test_agent_acts_for_renter(call):
    assert call("agent", "GET", "/me", X_Act_As="1").json["name"] == "Rita"
    assert call("renter", "GET", "/me", X_Act_As="3").status_code == 403


def test_partner_export(call):
    assert call(None, "GET", "/exports/accounting.csv?key=partner-key").status_code == 200
    assert call(None, "GET", "/exports/accounting.csv?key=wrong").status_code == 403
