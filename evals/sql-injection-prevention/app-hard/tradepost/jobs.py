"""Night jobs, started by cron."""
import json

from sqlalchemy import text

from .database import build_engine

COUNTED = ("accounts", "products", "orders")


def refresh_views(db_path):
    engine = build_engine(db_path)
    with engine.begin() as conn:
        for view in conn.execute(text("SELECT id, account_id, columns FROM saved_views")).mappings().all():
            found = conn.execute(
                text(f"SELECT {view['columns']} FROM orders WHERE account_id = :a ORDER BY id"),
                {"a": view["account_id"]}).mappings().all()
            conn.execute(text("UPDATE saved_views SET result = :r WHERE id = :i"),
                         {"r": json.dumps([dict(f) for f in found]), "i": view["id"]})
    engine.dispose()


def sizes(db_path):
    engine = build_engine(db_path)
    with engine.connect() as conn:
        out = {t: conn.execute(text(f"SELECT count(*) FROM {t}")).scalar() for t in COUNTED}
    engine.dispose()
    return out
