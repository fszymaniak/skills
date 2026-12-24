from flask import Blueprint, abort, g, jsonify, request

from . import service
from .access import check, require
from .db import rows, write

bp = Blueprint("bookings", __name__)


@bp.get("/bookings")
def mine():
    return jsonify(rows("SELECT id, vehicle_id, day FROM bookings WHERE user_id = ? ORDER BY id", (g.user["id"],)))


@bp.post("/bookings")
def book():
    body = request.get_json()
    cur = write("INSERT INTO bookings (user_id, vehicle_id, day) VALUES (?, ?, ?)",
                (g.user["id"], int(body["vehicle_id"]), body["day"]))
    return jsonify({"id": cur.lastrowid}), 201


@bp.get("/bookings/all")
@require("bookings:read_all")
def everyone():
    return jsonify(rows("SELECT id, user_id, vehicle_id, day FROM bookings ORDER BY id"))


@bp.put("/bookings/<int:booking_id>")
def move(booking_id):
    if service.owner_of(booking_id) != g.user["id"] and not check("bookings:change"):
        abort(404)
    service.move_booking(booking_id, request.get_json()["day"])
    return "", 204


OPERATIONS = {
    "move_booking": service.move_booking,
    "block_vehicle": lambda vehicle_id: service.set_state(vehicle_id, "blocked"),
    "record_service": service.record,
}


@bp.post("/batch")
def batch():
    """Body: [{"op": "...", "args": {...}}]. Runs the operations in order."""
    steps = request.get_json()
    if any(step.get("op") not in OPERATIONS for step in steps):
        abort(400)
    for step in steps:
        OPERATIONS[step["op"]](**step["args"])
    return jsonify({"done": len(steps)})
