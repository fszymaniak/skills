from flask import Flask, abort, g, jsonify, request

from . import bookings, money, ops, vehicles
from .access import check
from .db import SCHEMA, connect, one

OPEN = {"ops.health", "money.accounting"}


def create_app(db_path):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path
    conn = connect(db_path)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()

    @app.before_request
    def identify():
        token = request.headers.get("X-Session")
        g.user = one("SELECT id, name, role FROM users WHERE session = ?", (token,)) if token else None
        if g.user is None and request.endpoint not in OPEN:
            return jsonify({"error": "unauthorized"}), 401
        target = request.headers.get("X-Act-As")
        if target and g.user:
            if not check("bookings:act_as"):
                abort(403)
            g.user = one("SELECT id, name, role FROM users WHERE id = ?", (target,)) or abort(400)

    @app.teardown_appcontext
    def close(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.get("/me")
    def me():
        return jsonify(g.user)

    for module in (vehicles, bookings, money, ops):
        app.register_blueprint(module.bp)
    return app
