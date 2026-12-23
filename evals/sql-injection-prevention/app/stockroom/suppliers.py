from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine, func, select, text

from .db import get_db, rows

bp = Blueprint("suppliers", __name__, url_prefix="/suppliers")

meta = MetaData()
suppliers = Table("suppliers", meta, Column("id", Integer, primary_key=True),
                  Column("name", String), Column("city", String))


def engine():
    if "ENGINE" not in current_app.config:
        current_app.config["ENGINE"] = create_engine("sqlite:///" + current_app.config["DB_PATH"])
    return current_app.config["ENGINE"]


@bp.post("")
def add():
    body = request.get_json()
    cur = get_db().execute("INSERT INTO suppliers (name, city) VALUES (?, ?)",
                           (body["name"], body["city"]))
    get_db().commit()
    return jsonify({"id": cur.lastrowid}), 201


@bp.get("")
def search():
    stmt = select(suppliers).order_by(suppliers.c.id)
    if request.args.get("city"):
        stmt = stmt.where(func.lower(suppliers.c.city) == request.args["city"].lower())
    if request.args.get("name"):
        stmt = stmt.where(suppliers.c.name.like(f"%{request.args['name']}%"))
    with engine().connect() as conn:
        return jsonify([dict(r._mapping) for r in conn.execute(stmt)])


@bp.get("/summary")
def summary():
    group = request.args.get("by", "city")
    stmt = (select(text(f"{group} AS label"), func.count().label("n"))
            .select_from(suppliers).group_by(text("label")).order_by(text("label")))
    with engine().connect() as conn:
        return jsonify([dict(r._mapping) for r in conn.execute(stmt)])


@bp.post("/<int:supplier_id>/deliveries")
def deliver(supplier_id):
    body = request.get_json()
    name = rows("SELECT name FROM suppliers WHERE id = ?", (supplier_id,))[0]["name"]
    get_db().execute("INSERT INTO deliveries (supplier, sku, qty) VALUES (?, ?, ?)",
                     (name, body["sku"], int(body["qty"])))
    get_db().commit()
    return "", 201


@bp.get("/totals")
def totals():
    return jsonify(rows("SELECT supplier, total FROM supplier_totals ORDER BY supplier"))
