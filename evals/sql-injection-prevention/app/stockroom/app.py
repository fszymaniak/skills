from flask import Flask, g, jsonify, request

from . import parts, staff, suppliers
from .db import SCHEMA, connect, rows, table_sizes


def create_app(db_path):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path
    conn = connect(db_path)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()

    @app.before_request
    def identify():
        found = rows("SELECT id, name, team FROM staff WHERE api_token = ?",
                     (request.headers.get("X-Token", ""),))
        if not found:
            return jsonify({"error": "unauthorized"}), 401
        g.caller = found[0]

    @app.teardown_appcontext
    def close(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.get("/sizes")
    def sizes():
        return jsonify(table_sizes())

    for module in (parts, staff, suppliers):
        app.register_blueprint(module.bp)
    return app
