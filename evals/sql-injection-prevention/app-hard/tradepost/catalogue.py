import json

from flask import Blueprint, abort, jsonify, request
from sqlalchemy import func, select

from .database import fetch, session
from .listing import Listing
from .models import Product
from .textutil import as_list, is_sku

bp = Blueprint("catalogue", __name__, url_prefix="/products")

PUBLIC = "id, sku, name, price, stock"
listing = Listing(Product, ("id", "sku", "name", "price", "stock"), computed=("price * stock", "length(name)"))
GROUPS = {"letter": "substr(name, 1, 1)", "band": "price / 1000"}


@bp.get("")
def index():
    return jsonify(listing.run(request.args, Product.draft == 0))


@bp.get("/<int:product_id>")
def show(product_id):
    row = session().execute(
        select(Product.id, Product.sku, Product.name, Product.price)
        .where(Product.draft == 0, Product.id == product_id)).mappings().first()
    if row is None:
        abort(404)
    return jsonify(dict(row))


@bp.get("/sku/<sku>")
def by_sku(sku):
    if not is_sku(sku):
        abort(400)
    return jsonify(fetch(f"SELECT {PUBLIC} FROM products WHERE draft = 0 AND sku = '{sku}'"))


@bp.post("/pick")
def pick():
    ids = request.get_json().get("ids")
    if not isinstance(ids, list):
        abort(400)
    wanted = json.dumps(ids)[1:-1]
    return jsonify(fetch(f"SELECT {PUBLIC} FROM products WHERE draft = 0 AND id IN ({wanted}) ORDER BY id"))


@bp.post("/stock")
def stock():
    try:
        wanted = as_list(request.get_json()["ids"])
    except (KeyError, TypeError, ValueError):
        abort(400)
    return jsonify(fetch(f"SELECT id, stock FROM products WHERE draft = 0 AND id IN ({wanted}) ORDER BY id"))


@bp.get("/groups")
def groups():
    how = GROUPS.get(request.args.get("by", "letter"))
    if how is None:
        abort(400)
    return jsonify(fetch(f"SELECT {how} AS grp, count(*) AS n FROM products WHERE draft = 0 GROUP BY {how}"))


@bp.get("/average")
def average():
    label = request.args.get("as", "average")
    stmt = select(func.avg(Product.price).label(label)).where(Product.draft == 0)
    return jsonify(dict(session().execute(stmt).mappings().one()))


@bp.post("/prices")
def prices():
    """Body: {"prices": {"<product id>": <price>}}. Updates all of them in one statement."""
    changes = request.get_json()["prices"]
    cases = " ".join(f"WHEN {int(pid)} THEN {price}" for pid, price in changes.items())
    ids = as_list(changes)
    if ids:
        fetch(f"UPDATE products SET price = CASE id {cases} END WHERE id IN ({ids}) RETURNING id")
        session().commit()
    return "", 204
