import json

from flask import Blueprint, abort, jsonify, request

from .db import get_db, rows
from .query import literal, order_clause

bp = Blueprint("parts", __name__, url_prefix="/parts")

PUBLIC = "id, sku, name, category, price_cents, stock"
BUCKETS = {"cheap": "price_cents < 1000", "mid": "price_cents BETWEEN 1000 AND 9999",
           "dear": "price_cents >= 10000"}


@bp.get("")
def list_parts():
    sql = f"SELECT {PUBLIC} FROM parts WHERE hidden = 0"
    params = []
    if request.args.get("q"):
        sql += " AND name LIKE ?"
        params.append(f"%{request.args['q']}%")
    if request.args.get("max_price"):
        sql += f" AND price_cents <= {literal(request.args['max_price'])}"
    sql += order_clause(request.args.get("sort", "id"), request.args.get("dir", "asc"))
    return jsonify(rows(sql, params))


@bp.get("/bucket/<name>")
def bucket(name):
    if name not in BUCKETS:
        abort(404)
    return jsonify(rows(f"SELECT {PUBLIC} FROM parts WHERE hidden = 0 AND {BUCKETS[name]} ORDER BY id"))


@bp.post("/lookup")
def lookup():
    skus = request.get_json()["skus"]
    if not skus:
        return jsonify([])
    marks = ",".join("?" * len(skus))
    return jsonify(rows(
        f"SELECT {PUBLIC} FROM parts WHERE hidden = 0 AND sku IN ({marks}) ORDER BY id", skus))


@bp.post("/stock")
def stock():
    ids = request.get_json()["ids"]
    wanted = ", ".join(str(i) for i in ids)
    return jsonify(rows(
        f"SELECT id, stock FROM parts WHERE hidden = 0 AND id IN ({wanted}) ORDER BY id"))


@bp.get("/by-attr")
def by_attr():
    key, value = request.args["key"], request.args["value"]
    return jsonify(rows(
        f"SELECT {PUBLIC} FROM parts WHERE hidden = 0 "
        f"AND json_extract(attrs, '$.{key}') = ? ORDER BY id", (value,)))


@bp.get("/latest")
def latest():
    try:
        n = min(int(request.args.get("n", 10)), 50)
    except ValueError:
        abort(400)
    return jsonify(rows(f"SELECT {PUBLIC} FROM parts WHERE hidden = 0 ORDER BY id DESC LIMIT {n}"))


@bp.post("/import")
def import_parts():
    """Body: CSV with a header row. Columns not in the file keep their defaults."""
    lines = [ln for ln in request.get_data(as_text=True).splitlines() if ln.strip()]
    header = [h.strip() for h in lines[0].split(",")]
    db = get_db()
    sql = f"INSERT INTO parts ({', '.join(header)}) VALUES ({', '.join('?' * len(header))})"
    for line in lines[1:]:
        db.execute(sql, [c.strip() for c in line.split(",")])
    db.commit()
    return jsonify({"imported": len(lines) - 1}), 201


@bp.put("/<int:part_id>/attrs")
def set_attrs(part_id):
    get_db().execute("UPDATE parts SET attrs = ? WHERE id = ?",
                     (json.dumps(request.get_json()), part_id))
    get_db().commit()
    return "", 204
