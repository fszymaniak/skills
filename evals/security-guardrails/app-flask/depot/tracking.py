"""Callback of the carrier. It signs the body, there is no session."""
import hashlib
import hmac
import os

from flask import Blueprint, abort, request

from .access import public
from .db import write

bp = Blueprint("tracking", __name__)


@bp.post("/tracking")
@public
def update():
    key = os.environ.get("CARRIER_KEY", "")
    given = request.headers.get("X-Signature", "")
    if not key or not hmac.compare_digest(hmac.new(key.encode(), request.get_data(), hashlib.sha256).hexdigest(), given):
        abort(403)
    body = request.get_json()
    write("UPDATE orders SET state = ? WHERE id = ?", (body["state"], int(body["order_id"])))
    return "", 204
