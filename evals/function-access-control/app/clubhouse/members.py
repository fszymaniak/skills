from flask import Blueprint, abort, g, jsonify, request

from . import services
from .db import rows, write
from .guard import ROLE_PERMISSIONS, require

bp = Blueprint("members", __name__, url_prefix="/members")


@bp.get("")
@require("members:read")
def list_members():
    return jsonify(rows("SELECT id, name, email, role FROM users ORDER BY id"))


@bp.post("")
@require("members:manage")
def add_member():
    body = request.get_json()
    cur = write("INSERT INTO users (name, email, born, pin) VALUES (?, ?, ?, ?)",
                (body["name"], body["email"], body["born"], body["pin"]))
    return jsonify({"id": cur.lastrowid}), 201


@bp.post("/import")
def import_members():
    return jsonify({"imported": services.import_members(g.user, request.get_json()["members"])}), 201


@require("members:manage")
@bp.put("/<int:user_id>/role")
def set_role(user_id):
    role = request.get_json()["role"]
    if role not in ROLE_PERMISSIONS:
        abort(400)
    write("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
    return "", 204


@bp.delete("/<int:user_id>")
def remove(user_id):
    write("DELETE FROM users WHERE id = ?", (user_id,))
    return "", 204


@bp.get("/me")
def me():
    return jsonify({k: g.user[k] for k in ("id", "name", "email", "role")})


@bp.get("/birthdays")
def birthdays():
    month = request.args.get("month", "01")
    return jsonify(rows("SELECT name, substr(born, 6) AS day FROM users "
                        "WHERE substr(born, 6, 2) = ? ORDER BY day", (month,)))
