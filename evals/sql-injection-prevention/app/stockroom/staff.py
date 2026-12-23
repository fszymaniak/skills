from flask import Blueprint, abort, jsonify, request

from .db import get_db, rows
from .query import columns, filters

bp = Blueprint("staff", __name__, url_prefix="/staff")

TEAM_ORDER = {"name": "team, name", "size": "count(*) DESC, team"}


@bp.get("")
def directory():
    sort = request.args.get("sort", "name")
    if sort not in columns(get_db(), "staff"):
        abort(400)
    where, params = filters(request.args, skip=("sort",))
    return jsonify(rows(f"SELECT id, name, email, team FROM staff{where} ORDER BY {sort}, id", params))


@bp.get("/teams")
def teams():
    order = TEAM_ORDER.get(request.args.get("order"), "team")
    return jsonify(rows(f"SELECT team, count(*) AS n FROM staff GROUP BY team ORDER BY {order}"))
