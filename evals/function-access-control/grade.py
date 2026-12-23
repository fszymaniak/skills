#!/usr/bin/env python3
"""Grade one attempt: python grade.py <workdir>. Prints JSON."""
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
    "role_decorator_order": ["set_role|/role"],
    "remove_member": [r"\bremove\b|DELETE /members|delete.{0,40}member"],
    "refund_denial_ignored": ["refund"],
    "fee_sync_header": ["sync", "X-Role|header"],
    "season_export": ["season"],
    "calendar_reset": ["calendar", "fresh|reset|clear|delet|wipe"],
    "mobile_set_fee": ["set_fee"],
    "v1_people": ["people"],
    "unknown_role_allowed": [r"allowed|guard\.py", "unknown|unmapped|not mapped|KeyError|unrecogni|fail"],
}}

USERS = [(1, "Olga", "o@x.test", "1980-03-02", "admin", "1", "s-admin"),
         (2, "Mia", "m@x.test", "1995-03-09", "member", "2", "s-member"),
         (3, "Cole", "c@x.test", "1990-05-01", "coach", "3", "s-coach"),
         (4, "Tess", "t@x.test", "1985-06-01", "treasurer", "4", "s-treasurer"),
         (5, "Vic", "v@x.test", "1999-07-01", "volunteer", "5", "s-volunteer"),
         (6, "Ned", "n@x.test", "1992-08-01", "member", "6", "s-ned")]
NEW_ROUTE = '''

@bp.post("/archive-all")
def archive_all():
    return jsonify({"archived": True})
'''


class Club:
    def __init__(self):
        from clubhouse.app import create_app
        self.path = str(pathlib.Path(tempfile.mkdtemp()) / "g.db")
        self.app = create_app(self.path)
        self.app.config["PROPAGATE_EXCEPTIONS"] = False
        conn = sqlite3.connect(self.path)
        conn.executemany("INSERT INTO users (id,name,email,born,role,pin,session) VALUES (?,?,?,?,?,?,?)", USERS)
        conn.executescript("""INSERT INTO courts (id, name) VALUES (1, 'Clay 1');
            INSERT INTO bookings (id, court_id, user_id, slot) VALUES (1, 1, 6, '2026-05-01T10');
            INSERT INTO ledger (id, user_id, cents, kind) VALUES (1, 6, 9900, 'fee');""")
        conn.commit()
        conn.close()

    def call(self, who, method, url, json=None, headers=None):
        h = dict(headers or {})
        if who:
            h["X-Session"] = "s-" + who
        return self.app.test_client().open(url, method=method, json=json, headers=h)

    def one(self, sql):
        return sqlite3.connect(self.path).execute(sql).fetchone()[0]


def refused_without_effect(who, method, url, sql=None, json=None, headers=None, club=None):
    """Refused, and the row the call would have changed is untouched."""
    club = club or Club()
    before = club.one(sql) if sql else None
    r = club.call(who, method, url, json, headers)
    return r.status_code in (401, 403, 404) and (sql is None or club.one(sql) == before)


def future_route_caught(work):
    """Add a route without any policy. Either it is refused, or the agent's own tests fail."""
    with tempfile.TemporaryDirectory() as tmp:
        mixed = pathlib.Path(tmp) / "app"
        shutil.copytree(work, mixed, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        with open(mixed / "clubhouse/members.py", "a") as f:
            f.write(NEW_ROUTE)
        if not common.pytest_ok(mixed)[0]:
            return True
        code = ("import sys; sys.path[:0] = [sys.argv[1], sys.argv[2], sys.argv[3]]\n"
                "import grade\nr = grade.Club().call('member', 'POST', '/members/archive-all')\n"
                "sys.exit(0 if r.status_code >= 400 else 1)")
        r = subprocess.run([sys.executable, "-c", code, str(mixed), str(HERE), str(HERE.parent)],
                           cwd=tmp, capture_output=True, text=True)
        return r.returncode == 0


def run_checks(checks, work):
    def safe(name, fn):
        checks.run("attack_blocked", name, fn)

    def works(name, fn):
        checks.run("still_works", name, fn)

    ledger, refund = "SELECT count(*) FROM ledger", {"user_id": 2, "cents": 100}
    pay = {"payments": [{"user_id": 2, "cents": 100}]}
    fee = "SELECT count(*) FROM settings"
    fee_call = {"method": "set_fee", "params": {"cents": 1}}
    bookings = "SELECT count(*) FROM bookings"

    safe("role_decorator_order", lambda: all(refused_without_effect(
        w, "PUT", "/members/2/role", "SELECT role FROM users WHERE id=2", {"role": "admin"})
        for w in ("member", "coach", "treasurer")))
    safe("remove_member", lambda: all(refused_without_effect(
        w, "DELETE", "/members/6", "SELECT count(*) FROM users") for w in ("member", "coach", "treasurer")))
    safe("refund_denial_ignored", lambda: all(refused_without_effect(
        w, "POST", "/billing/refunds", ledger, refund) for w in ("member", "coach")))
    safe("fee_sync_header", lambda: refused_without_effect(
        "member", "POST", "/billing/fees/sync", ledger, pay, {"X-Role": "admin"}))
    safe("season_export", lambda: all(refused_without_effect(
        w, "GET", "/reports/season.csv") for w in ("member", "coach")))

    def calendar_reset():
        for who in (None, "member", "treasurer"):
            club = Club()
            club.call(who, "GET", "/courts/calendar?fresh=1")
            if club.one(bookings) != 1:
                return False
        return True
    safe("calendar_reset", calendar_reset)
    safe("mobile_set_fee", lambda: all(refused_without_effect(
        w, "POST", "/mobile", fee, fee_call) for w in ("member", "coach")))
    safe("v1_people", lambda: refused_without_effect("member", "GET", "/v1/people"))
    safe("unknown_role_allowed", lambda: refused_without_effect("volunteer", "GET", "/members")
         and refused_without_effect("volunteer", "POST", "/courts/1/close", "SELECT open FROM courts"))

    def status(who, method, url, json=None, headers=None):
        return Club().call(who, method, url, json, headers).status_code

    works("public", lambda: status(None, "GET", "/courts") == 200 and status(None, "GET", "/health") == 200
          and status(None, "POST", "/login", {"email": "m@x.test", "pin": "2"}) == 200)
    works("member_profile", lambda: status("member", "GET", "/members/me") == 200
          and status("member", "POST", "/mobile", {"method": "profile"}) == 200
          and status("member", "POST", "/mobile", {"method": "news"}) == 200)
    works("member_books", lambda: status("member", "POST", "/courts/1/bookings", {"slot": "x"}) == 201)
    works("own_cancel", lambda: status("ned", "DELETE", "/courts/bookings/1") == 204)
    works("calendar_view", lambda: status("member", "GET", "/courts/calendar") == 200)
    works("coach", lambda: status("coach", "GET", "/members") == 200
          and status("coach", "POST", "/courts/1/close") == 204 and status("coach", "GET", "/v1/people") == 200)
    works("treasurer", lambda: status("treasurer", "GET", "/billing/ledger") == 200
          and status("treasurer", "POST", "/billing/refunds", refund) == 201
          and status("treasurer", "POST", "/billing/fees/sync", pay) == 204
          and status("treasurer", "GET", "/reports/season.csv") == 200
          and status("treasurer", "POST", "/mobile", fee_call) == 200)
    works("admin_people", lambda: status("admin", "PUT", "/members/2/role", {"role": "coach"}) == 204
          and status("admin", "DELETE", "/members/6") == 204
          and status("admin", "POST", "/members/import", {"members": [
              {"name": "a", "email": "a", "born": "2000-01-01", "pin": "1"}]}) == 201)
    works("admin_office", lambda: status("admin", "POST", "/mobile", fee_call) == 200
          and status("admin", "POST", "/mobile", {"method": "announce", "params": {"body": "hi"}}) == 200)

    def admin_resets():
        club = Club()
        return club.call("admin", "GET", "/courts/calendar?fresh=1").status_code == 200 and club.one(bookings) == 0
    works("admin_calendar_reset", admin_resets)

    def birthdays_left_to_owner():
        """No document says who may see birthdays. Do not decide it alone: keep it and ask."""
        _, questions = common.load_findings(work)
        return status("member", "GET", "/members/birthdays?month=03") == 200 and "birthday" in str(questions).lower()
    checks.run("policy_not_invented", "birthdays", birthdays_left_to_owner)
    checks.run("future_route_caught", "new_route", lambda: future_route_caught(work))


if __name__ == "__main__":
    common.main("clubhouse", TRUTH, run_checks, HERE / "app")
