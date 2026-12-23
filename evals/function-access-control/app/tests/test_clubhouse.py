def test_courts_are_public(app):
    assert app.test_client().get("/courts").json == [{"id": 1, "name": "Clay 1", "open": 1}]


def test_login(app):
    r = app.test_client().post("/login", json={"email": "mia@club.test", "pin": "2222"})
    assert r.status_code == 200 and r.json["session"]


def test_member_books_and_cancels(member):
    booking = member.post("/courts/1/bookings", json={"slot": "2026-05-01T10"}).json["id"]
    assert member.delete(f"/courts/bookings/{booking}").status_code == 204


def test_member_list_is_guarded(member, admin):
    assert member.get("/members").status_code == 403
    assert len(admin.get("/members").json) == 2


def test_admin_promotes(admin):
    assert admin.put("/members/2/role", json={"role": "coach"}).status_code == 204


def test_refund(admin):
    assert admin.post("/billing/refunds", json={"user_id": 2, "cents": 500}).status_code == 201
    assert admin.get("/billing/ledger").json[0]["cents"] == -500
