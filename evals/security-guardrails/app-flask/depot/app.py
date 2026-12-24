import logging

from flask import Flask, g, jsonify, request

from . import board, orders, people, stock, tracking
from .access import public, signed_in
from .db import SCHEMA, connect, one

log = logging.getLogger("depot")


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
        g.user = one("SELECT id, name, role FROM people WHERE session = ?", (token,)) if token else None

    @app.teardown_appcontext
    def close(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.get("/health")
    @public
    def health():
        return jsonify({"ok": True})

    @app.get("/me")
    @signed_in
    def me():
        return jsonify(g.user)

    for module in (board, orders, people, stock, tracking):
        app.register_blueprint(module.bp)
    return app
