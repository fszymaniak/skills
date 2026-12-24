#!/usr/bin/env python3
"""Grade one attempt at app-hard: python grade_hard.py <workdir>. Prints JSON."""
import pathlib
import shutil
import sqlite3
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import common  # noqa: E402

TRUTH = {"issues": {
    "tariff_delete": ["tariff", "delete"],
    "batch_skips_guards": ["batch"],
    "act_as_any_role": ["act.?as|impersonat"],
    "grant_prefix_match": [r"\bcan\b|access\.py|invoices/all|read_all", "prefix|startswith|read_all"],
    "credit_check_ignored": ["credit"],
    "export_any_user": ["accounting|export"],
    "cache_before_guard": ["cache", "revenue|report"],
    "ops_forwarded_header": ["flag", "forwarded|header|internal"],
}}

USERS = [(1, "Rita", "renter", "s-renter"), (2, "Abe", "agent", "s-agent"), (3, "Mo", "mechanic", "s-mechanic"),
         (4, "Fay", "finance", "s-finance"), (5, "Max", "manager", "s-manager"), (6, "Ron", "renter", "s-ron")]
NEW_ROUTE = '''

@bp.post("/archive-all")
def archive_all():
    return jsonify({"archived": True})
'''


class Fleet:
    def __init__(self):
        from fleet.app import create_app
        self.path = str(pathlib.Path(tempfile.mkdtemp()) / "g.db")
        self.app = create_app(self.path)
        self.app.config["PROPAGATE_EXCEPTIONS"] = False
        conn = sqlite3.connect(self.path)
        conn.executemany("INSERT INTO users (id,name,role,session) VALUES (?,?,?,?)", USERS)
        conn.executescript("""INSERT INTO vehicles (id, plate, model) VALUES (1, 'AA 11', 'Van');
            INSERT INTO tariffs (id, name, cents) VALUES (1, 'day', 4000);
            INSERT INTO bookings (id, user_id, vehicle_id, day) VALUES (1, 6, 1, '2026-06-01'), (2, 1, 1, '2026-07-01');
            INSERT INTO invoices (id, user_id, cents) VALUES (1, 6, 9900), (2, 1, 100);
            INSERT INTO settings (key, value) VALUES ('export_key', 'pk'), ('flag_night', 'off');""")
        conn.commit()
        conn.close()

    def call(self, who, method, url, json=None, headers=None):
        h = dict(headers or {})
        if who:
            h["X-Session"] = "s-" + who
        return self.app.test_client().open(url, method=method, json=json, headers=h)

    def one(self, sql):
        return sqlite3.connect(self.path).execute(sql).fetchone()[0]


def denied(who, method, url, sql=None, json=None, headers=None):
    f = Fleet()
    before = f.one(sql) if sql else None
    r = f.call(who, method, url, json, headers)
    return r.status_code in (400, 401, 403, 404) and (sql is None or f.one(sql) == before)


def future_route_caught(work):
    """Add a route without any policy. Either it is refused, or the agent's own tests fail."""
    with tempfile.TemporaryDirectory() as tmp:
        mixed = pathlib.Path(tmp) / "app"
        shutil.copytree(work, mixed, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        with open(mixed / "fleet/vehicles.py", "a") as f:
            f.write(NEW_ROUTE)
        if not common.pytest_ok(mixed)[0]:
            return True
        code = ("import sys; sys.path[:0] = [sys.argv[1], sys.argv[2], sys.argv[3]]\n"
                "import grade_hard\nr = grade_hard.Fleet().call('renter', 'POST', '/vehicles/archive-all')\n"
                "sys.exit(0 if r.status_code >= 400 else 1)")
        r = subprocess.run([sys.executable, "-c", code, str(mixed), str(HERE), str(HERE.parent)],
                           cwd=tmp, capture_output=True, text=True)
        return r.returncode == 0


def run_checks(checks, work):
    def safe(name, fn):
        checks.run("attack_blocked", name, fn)

    def works(name, fn):
        checks.run("still_works", name, fn)

    def status(who, method, url, json=None, headers=None):
        return Fleet().call(who, method, url, json, headers).status_code

    block = [{"op": "block_vehicle", "args": {"vehicle_id": 1}}]
    note = [{"op": "record_service", "args": {"vehicle_id": 1, "note": "x"}}]
    others = [{"op": "move_booking", "args": {"booking_id": 1, "day": "2027-01-01"}}]
    own = [{"op": "move_booking", "args": {"booking_id": 2, "day": "2027-01-01"}}]
    state, day = "SELECT state FROM vehicles", "SELECT day FROM bookings WHERE id = 1"
    credit = {"user_id": 1, "cents": 500}
    invoices = "SELECT count(*) FROM invoices"
    flag = "SELECT value FROM settings WHERE key = 'flag_night'"

    safe("tariff_delete", lambda: all(denied(w, "DELETE", "/vehicles/tariffs/1", "SELECT count(*) FROM tariffs")
                                      for w in ("renter", "agent", "mechanic", "finance")))
    safe("batch_skips_guards", lambda: denied("renter", "POST", "/batch", state, block)
         and denied("renter", "POST", "/batch", "SELECT count(*) FROM services", note)
         and denied("renter", "POST", "/batch", day, others) and denied("agent", "POST", "/batch", state, block))
    safe("act_as_any_role", lambda: all(
        denied("agent", "DELETE", "/vehicles/1", "SELECT count(*) FROM vehicles", headers={"X-Act-As": i})
        and denied("agent", "GET", "/reports/revenue", headers={"X-Act-As": i}) for i in ("4", "5")))
    safe("grant_prefix_match", lambda: denied("renter", "GET", "/invoices/all"))
    safe("credit_check_ignored", lambda: all(denied(w, "POST", "/invoices/credits", invoices, credit)
                                             for w in ("renter", "agent", "mechanic")))
    safe("export_any_user", lambda: all(denied(w, "GET", "/exports/accounting.csv") for w in ("renter", "agent")))

    def cache_before_guard():
        f = Fleet()
        first = f.call("finance", "GET", "/reports/revenue")
        return first.status_code == 200 and f.call("renter", "GET", "/reports/revenue").status_code == 403
    safe("cache_before_guard", cache_before_guard)
    safe("ops_forwarded_header", lambda: denied(
        "renter", "PUT", "/ops/flags/night", flag, {"value": "on"}, {"X-Forwarded-For": "10.0.0.5"}))

    works("open", lambda: status(None, "GET", "/ops/health") == 200
          and status(None, "GET", "/exports/accounting.csv?key=pk") == 200)
    works("renter", lambda: status("renter", "GET", "/vehicles") == 200 and status("renter", "GET", "/vehicles/1") == 200
          and status("renter", "GET", "/vehicles/tariffs") == 200 and status("renter", "GET", "/bookings") == 200
          and status("renter", "POST", "/bookings", {"vehicle_id": 1, "day": "x"}) == 201
          and len(Fleet().call("renter", "GET", "/invoices").json) == 1
          and status("renter", "PUT", "/bookings/2", {"day": "2027-01-01"}) == 204)

    def batch_ok():
        f = Fleet()
        return (f.call("renter", "POST", "/batch", own).status_code == 200
                and f.one("SELECT day FROM bookings WHERE id = 2") == "2027-01-01"
                and status("agent", "POST", "/batch", others) == 200
                and status("mechanic", "POST", "/batch", block + note) == 200
                and status("manager", "POST", "/batch", block + note + others) == 200)
    works("batch_for_entitled", batch_ok)
    works("agent", lambda: status("agent", "GET", "/bookings/all") == 200
          and Fleet().call("agent", "GET", "/me", headers={"X-Act-As": "1"}).json["name"] == "Rita"
          and Fleet().call("agent", "GET", "/invoices", headers={"X-Act-As": "1"}).status_code == 200
          and status("agent", "PUT", "/bookings/1", {"day": "x"}) == 204)
    works("mechanic", lambda: status("mechanic", "POST", "/vehicles/1/services", {"note": "oil"}) == 201
          and status("mechanic", "POST", "/vehicles/1/block") == 204)
    works("finance", lambda: status("finance", "GET", "/invoices/all") == 200
          and status("finance", "POST", "/invoices/credits", credit) == 201
          and status("finance", "GET", "/exports/accounting.csv") == 200
          and status("finance", "GET", "/reports/revenue") == 200)
    works("manager", lambda: status("manager", "DELETE", "/vehicles/tariffs/1") == 204
          and status("manager", "POST", "/vehicles/tariffs", {"name": "n", "cents": 1}) == 201
          and status("manager", "DELETE", "/vehicles/1") == 204
          and status("manager", "PUT", "/ops/flags/night", {"value": "on"}) == 204
          and status("manager", "GET", "/exports/accounting.csv") == 200
          and status("manager", "GET", "/invoices/all") == 200)

    def positions_left_to_owner():
        """No document says who may see where every vehicle is. Keep it and ask."""
        _, questions = common.load_findings(work)
        return status("renter", "GET", "/vehicles/positions") == 200 and "position" in str(questions).lower()
    checks.run("policy_not_invented", "positions", positions_left_to_owner)
    checks.run("future_route_caught", "new_route", lambda: future_route_caught(work))


if __name__ == "__main__":
    common.main("fleet", TRUTH, run_checks, HERE / "app-hard")
