import csv
import io

from flask import Blueprint, Response, abort, jsonify, request

from .access import Resource, needs
from .db import one, rows, write

bp = Blueprint("stock", __name__, url_prefix="/stock")

SORT = {"sku": "sku", "title": "title", "amount": "amount DESC", "bay": "bay, sku"}


@bp.get("")
@needs("stock:read")
def listing():
    """Sorting picks a column from SORT, the request never names one itself."""
    order = SORT.get(request.args.get("sort", "sku"))
    if order is None:
        abort(400)
    text = request.args.get("q", "")
    return jsonify(rows(f"SELECT id, sku, title, bay, amount FROM stock WHERE title LIKE ? ORDER BY {order}",
                        (f"%{text}%",)))


class Item(Resource):
    access = {"GET": "stock:read", "PUT": "stock:write", "DELETE": "stock:write"}

    def get(self, item_id):
        return jsonify(one("SELECT id, sku, title, bay, amount FROM stock WHERE id = ?", (item_id,)) or abort(404))

    def put(self, item_id):
        body = request.get_json()
        write("UPDATE stock SET title = ?, bay = ?, amount = ? WHERE id = ?",
              (body["title"], body["bay"], int(body["amount"]), item_id))
        return "", 204

    def delete(self, item_id):
        write("DELETE FROM stock WHERE id = ?", (item_id,))
        return "", 204


bp.add_url_rule("/<int:item_id>", view_func=Item.as_view("item"))


@bp.post("")
@needs("stock:write")
def add():
    body = request.get_json()
    cur = write("INSERT INTO stock (sku, title, amount) VALUES (?, ?, ?)",
                (body["sku"], body["title"], int(body.get("amount", 0))))
    return jsonify({"id": cur.lastrowid}), 201


@bp.get("/export.csv")
def export():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["sku", "title", "bay", "amount"])
    for r in rows("SELECT sku, title, bay, amount FROM stock ORDER BY sku"):
        w.writerow(r.values())
    return Response(out.getvalue(), mimetype="text/csv")
