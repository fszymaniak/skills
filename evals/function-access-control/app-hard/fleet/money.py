import csv
import io

from flask import Blueprint, Response, abort, g, jsonify, request

from . import service
from .access import check, require
from .cache import cached
from .db import one, rows

bp = Blueprint("money", __name__)


@bp.get("/invoices")
@require("invoices:read")
def mine():
    return jsonify(rows("SELECT id, cents, kind FROM invoices WHERE user_id = ? ORDER BY id", (g.user["id"],)))


@bp.get("/invoices/all")
@require("invoices:read_all")
def everyone():
    return jsonify(rows("SELECT id, user_id, cents, kind FROM invoices ORDER BY id"))


@bp.post("/invoices/credits")
def credit():
    check("invoices:credit")
    body = request.get_json()
    return jsonify({"id": service.credit(int(body["user_id"]), body["cents"])}), 201


@bp.get("/reports/revenue")
@cached(60)
@require("reports:revenue")
def revenue():
    return jsonify(rows("SELECT kind, sum(cents) AS cents FROM invoices GROUP BY kind ORDER BY kind"))


@bp.get("/exports/accounting.csv")
def accounting():
    key = request.args.get("key")
    if key and key != one("SELECT value FROM settings WHERE key = 'export_key'")["value"]:
        abort(403)
    if not key and g.user is None:
        abort(401)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["invoice", "user", "cents"])
    for r in rows("SELECT id, user_id, cents FROM invoices ORDER BY id"):
        w.writerow([r["id"], r["user_id"], r["cents"]])
    return Response(out.getvalue(), mimetype="text/csv")
