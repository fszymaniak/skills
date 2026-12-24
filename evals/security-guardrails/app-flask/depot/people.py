import secrets

from flask import Blueprint, abort, jsonify, request

from .access import needs, public
from .db import one, rows, write

bp = Blueprint("people", __name__)


@bp.post("/login")
@public
def login():
    body = request.get_json()
    person = one("SELECT id FROM people WHERE name = ? AND pin = ?", (body["name"], body["pin"]))
    if person is None:
        abort(401)
    token = secrets.token_hex(16)
    write("UPDATE people SET session = ? WHERE id = ?", (token, person["id"]))
    return jsonify({"session": token})


@bp.get("/people")
@needs("people:read")
def listing():
    return jsonify(rows("SELECT id, name, role FROM people ORDER BY name"))


@bp.put("/people/<int:person_id>/role")
@needs("people:write")
def set_role(person_id):
    write("UPDATE people SET role = ? WHERE id = ?", (request.get_json()["role"], person_id))
    return "", 204
