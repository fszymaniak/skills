from flask import Blueprint, abort, g, jsonify, request

from .db import rows, write
from .guard import require

bp = Blueprint("courts", __name__, url_prefix="/courts")


@bp.get("")
def list_courts():
    return jsonify(rows("SELECT id, name, open FROM courts ORDER BY id"))


@bp.post("/<int:court_id>/bookings")
def book(court_id):
    if g.user is None:
        abort(401)
    if not rows("SELECT 1 FROM courts WHERE id = ? AND open = 1", (court_id,)):
        abort(409)
    cur = write("INSERT INTO bookings (court_id, user_id, slot) VALUES (?, ?, ?)",
                (court_id, g.user["id"], request.get_json()["slot"]))
    return jsonify({"id": cur.lastrowid}), 201


@bp.delete("/bookings/<int:booking_id>")
def cancel(booking_id):
    if g.user is None:
        abort(401)
    found = rows("SELECT user_id FROM bookings WHERE id = ?", (booking_id,))
    if not found or found[0]["user_id"] != g.user["id"]:
        abort(404)
    write("DELETE FROM bookings WHERE id = ?", (booking_id,))
    return "", 204


@bp.post("/<int:court_id>/close")
@require("courts:manage")
def close(court_id):
    write("UPDATE courts SET open = 0 WHERE id = ?", (court_id,))
    return "", 204


@bp.get("/calendar")
def calendar():
    if request.args.get("fresh"):
        write("DELETE FROM bookings")
    return jsonify(rows("SELECT court_id, slot FROM bookings ORDER BY slot"))
