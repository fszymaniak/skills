import logging

from flask import Blueprint, abort, jsonify, request

from .access import needs
from .db import one, rows, write

bp = Blueprint("orders", __name__, url_prefix="/orders")
log = logging.getLogger("depot.orders")

OPEN_ORDERS = (
    "SELECT o.id, o.customer, o.due, count(l.id) AS lines "
    "FROM orders o LEFT JOIN order_lines l ON l.order_id = o.id "
    "WHERE o.state != 'sent' "
    "GROUP BY o.id ORDER BY o.due, o.id"
)


@bp.get("")
@needs("orders:read")
def listing():
    return jsonify(rows(OPEN_ORDERS))


@bp.get("/<int:order_id>")
@needs("orders:read")
def show(order_id):
    order = one("SELECT id, customer, state, due FROM orders WHERE id = ?", (order_id,))
    if order is None:
        abort(404, description=f"Nothing to select from orders with id {order_id}")
    order["lines"] = rows("SELECT sku, amount FROM order_lines WHERE order_id = ? ORDER BY id", (order_id,))
    return jsonify(order)


@bp.post("")
@needs("orders:write")
def create():
    body = request.get_json()
    cur = write("INSERT INTO orders (customer, due) VALUES (?, ?)", (body["customer"], body.get("due", "")))
    for line in body.get("lines", []):
        write("INSERT INTO order_lines (order_id, sku, amount) VALUES (?, ?, ?)",
              (cur.lastrowid, line["sku"], int(line["amount"])))
    log.info(f"insert into orders done, id {cur.lastrowid}")
    return jsonify({"id": cur.lastrowid}), 201


@bp.post("/<int:order_id>/send")
@needs("orders:write")
def send(order_id):
    write("UPDATE orders SET state = 'sent' WHERE id = ?", (order_id,))
    return "", 204


@bp.post("/lookup")
@needs("orders:read")
def lookup():
    ids = [int(i) for i in request.get_json()["ids"]]
    if not ids:
        return jsonify([])
    marks = ", ".join("?" for _ in ids)
    return jsonify(rows(f"SELECT id, customer, state FROM orders WHERE id IN ({marks}) ORDER BY id", ids))
