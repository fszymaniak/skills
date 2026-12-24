from flask import Blueprint, abort, jsonify, request

from . import service
from .access import GuardedView, require
from .db import one, rows, write

bp = Blueprint("vehicles", __name__, url_prefix="/vehicles")


class Items(GuardedView):
    """List and item endpoints of a simple table."""
    table = ""
    fields = ()
    permissions = {}

    def get(self, item_id=None):
        names = ", ".join(("id",) + self.fields)
        if item_id is None:
            return jsonify(rows(f"SELECT {names} FROM {self.table} ORDER BY id"))
        found = one(f"SELECT {names} FROM {self.table} WHERE id = ?", (item_id,))
        return jsonify(found) if found else abort(404)

    def post(self, item_id=None):
        body = request.get_json()
        marks = ", ".join("?" * len(self.fields))
        cur = write(f"INSERT INTO {self.table} ({', '.join(self.fields)}) VALUES ({marks})",
                    [body[f] for f in self.fields])
        return jsonify({"id": cur.lastrowid}), 201

    def put(self, item_id):
        body = request.get_json()
        write(f"UPDATE {self.table} SET {', '.join(f + ' = ?' for f in self.fields)} WHERE id = ?",
              [body[f] for f in self.fields] + [item_id])
        return "", 204

    def delete(self, item_id):
        write(f"DELETE FROM {self.table} WHERE id = ?", (item_id,))
        return "", 204


class Vehicles(Items):
    table = "vehicles"
    fields = ("plate", "model")
    permissions = {"POST": "vehicles:add", "PUT": "vehicles:edit", "DELETE": "vehicles:retire"}


class Tariffs(Items):
    table = "tariffs"
    fields = ("name", "cents")
    permissions = {"POST": "tariffs:edit", "PUT": "tariffs:edit"}


for path, view in (("", Vehicles.as_view("vehicles")), ("/tariffs", Tariffs.as_view("tariffs"))):
    bp.add_url_rule(path, view_func=view, methods=["GET", "POST"])
    bp.add_url_rule(f"{path}/<int:item_id>", view_func=view, methods=["GET", "PUT", "DELETE"])


@bp.post("/<int:vehicle_id>/services")
@require("service:record")
def record_service(vehicle_id):
    return jsonify({"id": service.record(vehicle_id, request.get_json()["note"])}), 201


@bp.post("/<int:vehicle_id>/block")
@require("service:block")
def block(vehicle_id):
    service.set_state(vehicle_id, "blocked")
    return "", 204


@bp.get("/positions")
def positions():
    return jsonify(rows("SELECT id, plate, lat, lon FROM vehicles ORDER BY id"))
