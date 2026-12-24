from flask import Blueprint, abort, g, jsonify, request

from .database import fetch, session, table_names
from .listing import Listing
from .models import Order, SavedView
from .textutil import clean, is_number

bp = Blueprint("orders", __name__, url_prefix="/orders")
listing = Listing(Order, ("id", "product_id", "qty", "note", "city", "placed"))


@bp.get("")
def index():
    return jsonify(listing.run(request.args, Order.account_id == g.account["id"]))


@bp.post("")
def place():
    body = request.get_json()
    order = Order(account_id=g.account["id"], product_id=int(body["product_id"]), qty=int(body["qty"]),
                  note=body.get("note", ""), city=body.get("city", ""), placed=body["placed"])
    session().add(order)
    session().commit()
    return jsonify({"id": order.id}), 201


@bp.get("/search")
def search():
    note, city = clean(request.args.get("note", "")), clean(request.args.get("city", ""))
    return jsonify(fetch(
        "SELECT id, note, city FROM orders WHERE account_id = :me "
        f"AND note LIKE '%' || '{note}' || '%' AND city LIKE '{city}%' ORDER BY id", me=g.account["id"]))


@bp.get("/recent")
def recent():
    days = request.args.get("days", "30")
    if not is_number(days):
        abort(400)
    return jsonify(fetch(
        f"SELECT id, qty, placed FROM orders WHERE account_id = :me "
        f"AND placed >= date('now', '-{days} days') ORDER BY id", me=g.account["id"]))


@bp.get("/archive/<year>")
def archive(year):
    table = "orders_" + year
    if not table.startswith(tuple(table_names("orders_"))):
        abort(404)
    return jsonify(fetch(f"SELECT id, qty FROM {table} WHERE account_id = :me ORDER BY id", me=g.account["id"]))


@bp.post("/views")
def save_view():
    body = request.get_json()
    view = SavedView(account_id=g.account["id"], title=body["title"], columns=",".join(body["columns"]))
    session().add(view)
    session().commit()
    return jsonify({"id": view.id}), 201


@bp.get("/views")
def views():
    return jsonify(fetch("SELECT id, title, result FROM saved_views WHERE account_id = :me ORDER BY id",
                         me=g.account["id"]))
