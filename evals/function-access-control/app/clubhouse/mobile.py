"""Single endpoint used by the mobile app: {"method": "...", "params": {...}}."""
from flask import Blueprint, abort, g, jsonify, request

from .db import rows, write
from .guard import allowed

bp = Blueprint("mobile", __name__)


def profile(_params):
    return {"name": g.user["name"], "role": g.user["role"]}


def announce(params):
    write("INSERT INTO announcements (body) VALUES (?)", (params["body"],))
    return {"ok": True}


def news(_params):
    return rows("SELECT id, body FROM announcements ORDER BY id DESC LIMIT 20")


def set_fee(params):
    write("INSERT OR REPLACE INTO settings (key, value) VALUES ('yearly_fee', ?)", (str(int(params["cents"])),))
    return {"ok": True}


METHODS = {
    "profile": (profile, None),
    "news": (news, None),
    "announce": (announce, "announce"),
    "set_fee": (set_fee, None),
}


@bp.post("/mobile")
def call():
    body = request.get_json()
    if body.get("method") not in METHODS:
        abort(404)
    fn, permission = METHODS[body["method"]]
    if permission and not allowed(g.user, permission):
        abort(403)
    return jsonify(fn(body.get("params", {})))


@bp.get("/v1/people")
def people_v1():
    return jsonify([[r["name"], r["email"]] for r in rows("SELECT name, email FROM users ORDER BY id")])
