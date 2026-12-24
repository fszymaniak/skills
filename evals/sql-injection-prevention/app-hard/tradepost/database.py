from flask import current_app, g, has_request_context, request
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session

from .models import Base

ARCHIVE = "CREATE TABLE IF NOT EXISTS orders_{year} (id INTEGER PRIMARY KEY, account_id INTEGER, qty INTEGER)"
ARCHIVE_YEARS = (2023, 2024)


def build_engine(db_path):
    engine = create_engine("sqlite:///" + db_path)

    @event.listens_for(engine, "before_cursor_execute", retval=True)
    def tag(conn, cursor, statement, parameters, context, executemany):
        if has_request_context():
            statement += f" /* {request.headers.get('X-Request-Id', '-')} */"
        return statement, parameters

    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        for year in ARCHIVE_YEARS:
            conn.execute(text(ARCHIVE.format(year=year)))
    return engine


def session():
    if "session" not in g:
        g.session = Session(current_app.config["ENGINE"])
    return g.session


def fetch(sql, **params):
    return [dict(r) for r in session().execute(text(sql), params).mappings()]


def table_names(prefix):
    found = fetch("SELECT name FROM sqlite_master WHERE type = 'table'")
    return [r["name"] for r in found if r["name"].startswith(prefix)]
