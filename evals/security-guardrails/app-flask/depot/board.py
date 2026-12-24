from flask import Blueprint, jsonify

from .access import signed_in
from .db import rows

bp = Blueprint("board", __name__)


@bp.get("/notices")
@signed_in
def notices():
    return jsonify(rows("SELECT id, body FROM notices ORDER BY id DESC LIMIT 20"))
