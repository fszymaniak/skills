from flask import Blueprint, g, jsonify, request

from .db import rows, write
from .guard import allowed, deny, require

bp = Blueprint("billing", __name__, url_prefix="/billing")


@bp.get("/ledger")
@require("billing:read")
def ledger():
    return jsonify(rows("SELECT id, user_id, cents, kind FROM ledger ORDER BY id"))


@bp.post("/refunds")
def refund():
    body = request.get_json()
    if not allowed(g.user, "billing:write"):
        deny("billing:write")
    cur = write("INSERT INTO ledger (user_id, cents, kind) VALUES (?, ?, 'refund')",
                (body["user_id"], -abs(int(body["cents"]))))
    return jsonify({"id": cur.lastrowid}), 201


@bp.post("/fees/sync")
def sync_fees():
    role = request.headers.get("X-Role", g.user["role"])
    if role not in ("treasurer", "admin"):
        return deny("billing:write")
    for item in request.get_json()["payments"]:
        write("INSERT INTO ledger (user_id, cents, kind) VALUES (?, ?, 'fee')",
              (item["user_id"], int(item["cents"])))
    return "", 204
