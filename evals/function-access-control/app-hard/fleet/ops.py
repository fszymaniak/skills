from flask import Blueprint, abort, jsonify, request

from .access import check
from .db import rows, write

bp = Blueprint("ops", __name__, url_prefix="/ops")


def internal():
    return request.headers.get("X-Forwarded-For", "").startswith("10.")


@bp.get("/health")
def health():
    return jsonify({"ok": True})


@bp.get("/flags")
def flags():
    return jsonify(rows("SELECT key, value FROM settings WHERE key LIKE 'flag_%' ORDER BY key"))


@bp.put("/flags/<name>")
def set_flag(name):
    if not internal() and not check("ops:flags"):
        abort(403)
    write("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", ("flag_" + name, request.get_json()["value"]))
    return "", 204
