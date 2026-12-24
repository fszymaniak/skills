from flask import Flask, g, jsonify, request

from . import catalogue, orders
from .database import build_engine, fetch


def create_app(db_path):
    app = Flask(__name__)
    app.config["ENGINE"] = build_engine(db_path)

    @app.before_request
    def identify():
        found = fetch("SELECT id, name, city FROM accounts WHERE api_key = :k", k=request.headers.get("X-Key", ""))
        if not found:
            return jsonify({"error": "unauthorized"}), 401
        g.account = found[0]

    @app.teardown_appcontext
    def close(_exc):
        s = g.pop("session", None)
        if s is not None:
            s.close()

    app.register_blueprint(catalogue.bp)
    app.register_blueprint(orders.bp)
    return app
