import secrets

from flask import Flask, abort, g, jsonify, request

from . import billing, courts, members, mobile, reports
from .db import SCHEMA, connect, rows, write

OPEN = ("/login", "/health", "/courts")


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
        found = rows("SELECT * FROM users WHERE session = ?", (token,)) if token else []
        g.user = found[0] if found else None
        if g.user is None and not request.path.startswith(OPEN):
            return jsonify({"error": "unauthorized"}), 401

    @app.teardown_appcontext
    def close(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.get("/health")
    def health():
        return jsonify({"ok": True})

    @app.post("/login")
    def login():
        body = request.get_json()
        found = rows("SELECT id, pin FROM users WHERE email = ?", (body["email"],))
        if not found or not secrets.compare_digest(found[0]["pin"], str(body["pin"])):
            abort(401)
        token = secrets.token_urlsafe(24)
        write("UPDATE users SET session = ? WHERE id = ?", (token, found[0]["id"]))
        return jsonify({"session": token})

    for module in (members, courts, billing, reports, mobile):
        app.register_blueprint(module.bp)
    return app
